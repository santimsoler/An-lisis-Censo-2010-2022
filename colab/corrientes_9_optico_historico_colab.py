# ===== CELDA 9 - CORRIENTES: FOTOS OPTICAS DESDE 1984 (Landsat 4, 5, 7, 8, 9 y Sentinel-2) + RIO Y LLUVIA LARGOS =====
# Pegar en UNA celda de Colab y ejecutar. Por defecto hace Goya; para Capital poner CIUDADES = ["Corrientes"].
# Baja solo las fotos de dias con lluvia (20 mm o mas en los tres dias hasta la foto) o, en Goya, con el rio alto
# (4 m o mas), y ademas unas pocas fotos de dias secos por ano (una por trimestre) como linea de base.
# En Corrientes capital solo cuenta la lluvia. Tarda unos 30 a 60 minutos por ciudad. Si se corta, volver a ejecutar.
# Al terminar cada ciudad se baja optico_<ciudad>.zip al celular. Sin cuentas ni claves (Microsoft Planetary Computer).
# Por foto guarda una mascara de 10 m: bit 1 = agua (MNDWI > 0), bit 2 = agua clara (MNDWI > 0,2),
# bit 4 = agua segun la clasificacion propia del satelite, 128 = nube, sombra o sin dato.
# Ademas: altura del rio del INA desde 1960 y lluvia diaria desde 1980 (Open-Meteo, ERA5).
import subprocess, sys
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pystac-client", "planetary-computer", "rasterio"], check=False)
import os, json, time, zipfile, math, datetime as dt
import numpy as np, pandas as pd, requests, rasterio
from rasterio.vrt import WarpedVRT
from rasterio.transform import from_origin
from rasterio.enums import Resampling
import pystac_client, planetary_computer
from pyproj import Transformer

CIUDADES = ["Goya"]
NUBES_MAX_ESCENA = 80          # % de nubes de la escena completa; despues se mide la nubosidad sobre la ciudad
CLARO_MIN_CIUDAD = 0.5         # se guarda la foto si al menos la mitad de la ciudad se ve sin nubes
H = {"User-Agent": "Mozilla/5.0 (investigacion censo Corrientes)"}
CAJAS = {   # oeste, sur, este, norte (area urbana con 1,5 km de margen)
    "Corrientes": (-58.8722, -27.5689, -58.6481, -27.3906),
    "Goya": (-59.3730, -29.2522, -59.1802, -29.0885),
}
SERIES_RIO = {"Goya": [23, 26265, 6844], "Corrientes": [19, 26261, 6764]}   # hidrometros del INA (Parana)
RIO_ALTO = {"Goya": 4.0}        # en Corrientes capital solo importa la lluvia
LLUVIA_MIN = 20                 # mm en los tres dias hasta el dia de la foto
SECAS_POR_ANO = 4               # una por trimestre, con menos de 5 mm en la semana y el rio bajo
def log(m): print(m, flush=True)
def slug(n): return "".join(c for c in n.lower().replace(" ", "_") if c.isalnum() or c == "_")[:30]


def grilla(caja):
    o, s_, e, n = caja
    epsg = 32700 + int(((o + e) / 2 + 180) // 6) + 1
    tr = Transformer.from_crs(4326, epsg, always_xy=True)
    xs, ys = tr.transform([o, e, o, e], [s_, s_, n, n])
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    return epsg, from_origin(x0, y1, 10, 10), int(math.ceil((x1 - x0) / 10)), int(math.ceil((y1 - y0) / 10))


def leer(href, epsg, transf, w, h, metodo):
    with rasterio.open(planetary_computer.sign(href)) as src, WarpedVRT(
            src, crs=f"EPSG:{epsg}", transform=transf, width=w, height=h, resampling=metodo) as v:
        return v.read(1)


def mascara_landsat(it, g):
    qa = leer(it.assets["qa_pixel"].href, *g, Resampling.nearest).astype("uint16")
    malo = (qa == 0) | ((qa & 1) > 0) | ((qa & 2) > 0) | ((qa & 8) > 0) | ((qa & 16) > 0)
    agua_qa = (qa & 128) > 0
    ver = leer(it.assets["green"].href, *g, Resampling.bilinear).astype("float32") * 0.0000275 - 0.2
    swir = leer(it.assets["swir16"].href, *g, Resampling.bilinear).astype("float32") * 0.0000275 - 0.2
    return ver, swir, malo, agua_qa


def mascara_s2(it, g):
    scl = leer(it.assets["SCL"].href, *g, Resampling.nearest)
    malo = np.isin(scl, [0, 1, 3, 8, 9, 10])
    agua_qa = scl == 6
    corr = 1000 if it.datetime >= dt.datetime(2022, 1, 25, tzinfo=it.datetime.tzinfo) else 0   # BOA_ADD_OFFSET
    ver = (leer(it.assets["B03"].href, *g, Resampling.bilinear).astype("float32") - corr) / 10000
    swir = (leer(it.assets["B11"].href, *g, Resampling.bilinear).astype("float32") - corr) / 10000
    return ver, swir, malo, agua_qa


def series_diarias(OUT):
    ll = pd.read_csv(f"{OUT}/lluvia_diaria_1980.csv").set_index("time").precipitation_sum.fillna(0)
    ll.index = ll.index.astype(str)
    rio_d = None
    for f in sorted(os.listdir(OUT)):
        if not (f.startswith("rio_") and f.endswith(".csv")): continue
        x = pd.read_csv(f"{OUT}/{f}", header=None)
        x["dia"] = pd.to_datetime(x[0], utc=True, errors="coerce").dt.tz_convert("America/Argentina/Buenos_Aires").dt.date.astype(str)
        d = pd.to_numeric(x[x.columns[-2]], errors="coerce").groupby(x.dia).mean()
        d = d[(d > -5) & (d < 20)]
        rio_d = d if rio_d is None else rio_d.combine_first(d)
    return ll, rio_d


def elegir(nombre, items, OUT):
    ll, rio_d = series_diarias(OUT)
    l3 = ll.rolling(3).sum()                    # hasta el dia de la foto (Landsat y Sentinel-2 pasan a las 10-11)
    l7 = ll.rolling(7).sum()
    umbral_rio = RIO_ALTO.get(nombre)
    filas = []
    for col, it in items:
        d = it.datetime.astimezone(dt.timezone(dt.timedelta(hours=-3))).date().isoformat()
        r = rio_d.get(d, np.nan) if rio_d is not None else np.nan
        filas.append({"col": col, "it": it, "dia": d, "lluvia_3d": l3.get(d, np.nan), "lluvia_7d": l7.get(d, np.nan), "rio": r,
                      "nubes": it.properties.get("eo:cloud_cover", 100)})
    T = pd.DataFrame(filas)
    llueve = T.lluvia_3d >= LLUVIA_MIN
    alto = (T.rio >= umbral_rio) if umbral_rio else pd.Series(False, index=T.index)
    T["motivo"] = np.select([llueve & alto, llueve, alto], ["lluvia y rio alto", "lluvia", "rio alto"], "")
    seco = (T.motivo == "") & (T.lluvia_7d < 5) & ((T.rio < umbral_rio) | T.rio.isna() if umbral_rio else True)
    T["trim"] = T.dia.str[:4] + "-" + ((T.dia.str[5:7].astype(int) - 1) // 3).astype(str)
    base = T[seco].sort_values("nubes").groupby("trim").head(1).index
    T.loc[base, "motivo"] = "base seca"
    sel = T[T.motivo != ""]
    log(f"  fotos elegidas: {len(sel)} de {len(T)} -> " + ", ".join(f"{k}: {v}" for k, v in sel.motivo.value_counts().items()))
    if rio_d is not None:
        log(f"  rio con datos desde {rio_d.index.min()}; fotos sin dato de rio: {int(T.rio.isna().sum())}")
    sel[["dia", "col", "motivo", "lluvia_3d", "rio", "nubes"]].to_csv(f"{OUT}/fotos_elegidas.csv", index=False)
    return [(r.col, r.it) for r in sel.itertuples()]


def optico(nombre, caja, OUT):
    g = grilla(caja)
    epsg, transf, w, h = g
    json.dump({"epsg": epsg, "transform": list(transf)[:6], "ancho": w, "alto": h, "caja": caja,
               "bits": {"1": "MNDWI>0", "2": "MNDWI>0.2", "4": "agua segun QA/SCL", "128": "nube/sombra/sin dato"}},
              open(f"{OUT}/grilla.json", "w"), indent=1)
    cat = pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1")
    items = []
    for col, desde in [("landsat-c2-l2", "1984-01-01"), ("sentinel-2-l2a", "2016-01-01")]:
        q = {"eo:cloud_cover": {"lt": NUBES_MAX_ESCENA}}
        if col == "landsat-c2-l2":
            q["platform"] = {"in": ["landsat-4", "landsat-5", "landsat-7", "landsat-8", "landsat-9"]}
        r = list(cat.search(collections=[col], bbox=caja, datetime=f"{desde}/{dt.date.today()}", query=q).items())
        log(f"  {col}: {len(r)} escenas con menos de {NUBES_MAX_ESCENA}% de nubes")
        items += [(col, it) for it in r]
    items = elegir(nombre, items, OUT)
    os.makedirs(f"{OUT}/img", exist_ok=True)
    meta_f = f"{OUT}/fotos.csv"
    meta = pd.read_csv(meta_f).to_dict("records") if os.path.exists(meta_f) else []
    hechos = {m["id"] for m in meta}
    for i, (col, it) in enumerate(sorted(items, key=lambda x: x[1].datetime)):
        if it.id in hechos: continue
        f = f"{OUT}/img/{it.datetime:%Y%m%d_%H%M%S}_{it.id[-20:]}.npz"
        reg = {"id": it.id, "archivo": os.path.basename(f), "fecha": it.datetime.isoformat(),
               "satelite": it.properties.get("platform"), "nubes_escena": it.properties.get("eo:cloud_cover")}
        try:
            for intento in range(3):
                try:
                    ver, swir, malo, agua_qa = (mascara_landsat if col.startswith("landsat") else mascara_s2)(it, g)
                    break
                except Exception:
                    if intento == 2: raise
                    time.sleep(5 * (intento + 1))
            malo |= (ver <= -0.19) | (swir <= -0.19) | ~np.isfinite(ver) | ~np.isfinite(swir)
            claro = 1 - malo.mean()
            reg["claro_ciudad"] = round(float(claro), 3)
            if claro >= CLARO_MIN_CIUDAD:
                mndwi = (ver - swir) / np.maximum(ver + swir, 1e-4)
                m = (mndwi > 0).astype("uint8") | ((mndwi > 0.2).astype("uint8") << 1) | (agua_qa.astype("uint8") << 2)
                m[malo] = 128
                np.savez_compressed(f, m=m)
                reg["guardada"] = 1
            else:
                reg["guardada"] = 0
        except Exception as e:
            reg["error"] = type(e).__name__
        meta.append(reg)
        if len(meta) % 20 == 0:
            pd.DataFrame(meta).to_csv(meta_f, index=False)
        if i % 50 == 0: log(f"    {i + 1}/{len(items)} {it.datetime:%Y-%m-%d} {reg.get('satelite')}")
    pd.DataFrame(meta).to_csv(meta_f, index=False)
    M = pd.DataFrame(meta)
    log(f"  fotos guardadas (ciudad al menos mitad despejada): {int(M.get('guardada', pd.Series()).fillna(0).sum())} de {len(M)}; "
        f"errores: {int(M['error'].notna().sum()) if 'error' in M else 0}")


def lluvia(caja, OUT):
    f = f"{OUT}/lluvia_diaria_1980.csv"
    if os.path.exists(f): return
    lat, lon = (caja[1] + caja[3]) / 2, (caja[0] + caja[2]) / 2
    for intento in range(3):
        try:
            r = requests.get("https://archive-api.open-meteo.com/v1/archive", headers=H, timeout=600, params={
                "latitude": round(lat, 4), "longitude": round(lon, 4), "start_date": "1980-01-01",
                "end_date": (dt.date.today() - dt.timedelta(days=6)).isoformat(), "daily": "precipitation_sum",
                "timezone": "America/Argentina/Buenos_Aires"})
            if r.status_code == 200:
                pd.DataFrame(r.json()["daily"]).to_csv(f, index=False); log(f"  lluvia desde 1980: {len(r.json()['daily']['time'])} dias"); return
            log(f"    lluvia {r.status_code}")
        except Exception as e:
            log(f"    lluvia error {type(e).__name__}")
        time.sleep(15 * (intento + 1))


def rio(nombre, OUT):
    for sid in SERIES_RIO.get(nombre, []):
        f = f"{OUT}/rio_{sid}_desde1960.csv"
        if os.path.exists(f): continue
        try:
            r = requests.get("https://alerta.ina.gob.ar/a5/getObservaciones", headers=H, timeout=600, params={
                "tipo": "puntual", "series_id": sid, "timestart": "1960-01-01", "timeend": dt.date.today().isoformat(),
                "format": "csvless", "no_id": "true"})
            if r.status_code == 200 and len(r.text) > 50:
                open(f, "w").write(r.text)
                log(f"  rio serie {sid}: {r.text.count(chr(10))} datos, desde {r.text[:10]}")
            else:
                log(f"  rio serie {sid}: {r.status_code}")
        except Exception as e:
            log(f"  rio serie {sid}: {type(e).__name__}")


for nombre in (list(CAJAS) if CIUDADES == "todas" else CIUDADES):
    caja = CAJAS[nombre]; OUT = f"optico_{slug(nombre)}"; zf = OUT + ".zip"
    os.makedirs(OUT, exist_ok=True)
    log(f"\n===== {nombre} =====")
    lluvia(caja, OUT)
    rio(nombre, OUT)
    optico(nombre, caja, OUT)
    with zipfile.ZipFile(zf, "w", zipfile.ZIP_DEFLATED) as z:
        for raiz, _, archivos in os.walk(OUT):
            for a in archivos: z.write(os.path.join(raiz, a))
    log(f"LISTO -> {zf} {os.path.getsize(zf) / 1e6:.1f} MB")
    try:
        from google.colab import files; files.download(zf)
    except Exception:
        pass
print("\nSi algun zip no se descargo: icono de carpeta a la izquierda -> el zip -> tres puntitos -> Descargar")
