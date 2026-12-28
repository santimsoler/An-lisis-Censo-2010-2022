# ===== CELDA 10 - CORRIENTES: MODIS DIARIO (Terra y Aqua, 500 m, desde 2000) EN DIAS DE LLUVIA O RIO ALTO =====
# Pegar en UNA celda de Colab y ejecutar. Por defecto hace Goya; para Capital poner CIUDADES = ["Corrientes"].
# MODIS saca una foto por la manana (Terra, 10:30) y otra a la tarde (Aqua, 13:30) todos los dias desde 2000.
# Con 500 m no ve calles, pero si cuanto dura el agua en bañados, periferia y zonas bajas: sirve para ver si con
# el rio alto (bombeo) el agua tarda mas en irse. Baja los 10 dias siguientes a cada lluvia fuerte (40 mm o mas en
# dos dias), en Goya los dias con el rio alto (uno de cada tres) y una foto seca por mes como base.
# Necesita la celda 9 corrida antes en el mismo cuaderno (usa su lluvia y su rio); si no esta, los baja.
# Sin cuentas ni claves (Microsoft Planetary Computer). Si se corta, volver a ejecutar. Al final baja modis_<ciudad>.zip.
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
H = {"User-Agent": "Mozilla/5.0 (investigacion censo Corrientes)"}
CAJAS = {"Corrientes": (-58.8722, -27.5689, -58.6481, -27.3906), "Goya": (-59.3730, -29.2522, -59.1802, -29.0885)}
SERIES_RIO = {"Goya": [23, 26265, 6844], "Corrientes": [19, 26261, 6764]}
RIO_ALTO = {"Goya": 4.0}
LLUVIA_EVENTO, DIAS_DESPUES = 40, 10
COLECCIONES = ["modis-09GA-061"]          # reflectancia diaria 500 m con mascara de nubes (state_1km)
def log(m): print(m, flush=True)
def slug(n): return "".join(c for c in n.lower().replace(" ", "_") if c.isalnum() or c == "_")[:30]


def grilla(caja, res=250):
    o, s_, e, n = caja
    epsg = 32700 + int(((o + e) / 2 + 180) // 6) + 1
    tr = Transformer.from_crs(4326, epsg, always_xy=True)
    xs, ys = tr.transform([o, e, o, e], [s_, s_, n, n])
    x0, x1, y0, y1 = min(xs) - 1000, max(xs) + 1000, min(ys) - 1000, max(ys) + 1000
    return epsg, from_origin(x0, y1, res, res), int(math.ceil((x1 - x0) / res)), int(math.ceil((y1 - y0) / res))


def leer(href, epsg, transf, w, h, metodo):
    with rasterio.open(planetary_computer.sign(href)) as src, WarpedVRT(
            src, crs=f"EPSG:{epsg}", transform=transf, width=w, height=h, resampling=metodo) as v:
        return v.read(1)


def series(nombre, caja, OUT):
    # usa la lluvia y el rio de la celda 9 si estan; si no, los baja
    otro = f"optico_{slug(nombre)}"
    ll_f = next((f for f in [f"{otro}/lluvia_diaria_1980.csv", f"{OUT}/lluvia_diaria_1980.csv"] if os.path.exists(f)), None)
    if ll_f is None:
        lat, lon = (caja[1] + caja[3]) / 2, (caja[0] + caja[2]) / 2
        r = requests.get("https://archive-api.open-meteo.com/v1/archive", headers=H, timeout=600, params={
            "latitude": round(lat, 4), "longitude": round(lon, 4), "start_date": "1980-01-01",
            "end_date": (dt.date.today() - dt.timedelta(days=6)).isoformat(), "daily": "precipitation_sum",
            "timezone": "America/Argentina/Buenos_Aires"})
        ll_f = f"{OUT}/lluvia_diaria_1980.csv"; pd.DataFrame(r.json()["daily"]).to_csv(ll_f, index=False)
    ll = pd.read_csv(ll_f).set_index("time").precipitation_sum.fillna(0); ll.index = ll.index.astype(str)
    rio_d = None
    for sid in SERIES_RIO.get(nombre, []):
        f = next((x for x in [f"{otro}/rio_{sid}_desde1960.csv", f"{OUT}/rio_{sid}_desde1960.csv"] if os.path.exists(x)), None)
        if f is None:
            try:
                r = requests.get("https://alerta.ina.gob.ar/a5/getObservaciones", headers=H, timeout=600, params={
                    "tipo": "puntual", "series_id": sid, "timestart": "1960-01-01", "timeend": dt.date.today().isoformat(),
                    "format": "csvless", "no_id": "true"})
                if r.status_code != 200 or len(r.text) < 50: continue
                f = f"{OUT}/rio_{sid}_desde1960.csv"; open(f, "w").write(r.text)
            except Exception:
                continue
        x = pd.read_csv(f, header=None)
        x["dia"] = pd.to_datetime(x[0], utc=True, errors="coerce").dt.tz_convert("America/Argentina/Buenos_Aires").dt.date.astype(str)
        d = pd.to_numeric(x[x.columns[-2]], errors="coerce").groupby(x.dia).mean(); d = d[(d > -5) & (d < 20)]
        rio_d = d if rio_d is None else rio_d.combine_first(d)
    return ll, rio_d


def dias_elegidos(nombre, ll, rio_d):
    dias = pd.date_range("2000-03-01", dt.date.today() - dt.timedelta(days=3)).date.astype(str)
    l2 = ll.rolling(2).sum(); l7 = ll.rolling(7).sum()
    motivo = {}
    for d in dias:
        if l2.get(d, 0) >= LLUVIA_EVENTO:
            for k in range(0, DIAS_DESPUES + 1):
                dd = (dt.date.fromisoformat(d) + dt.timedelta(days=k)).isoformat()
                motivo.setdefault(dd, f"lluvia + {k} dias")
    u = RIO_ALTO.get(nombre)
    if u and rio_d is not None:
        alto = [d for d in dias if rio_d.get(d, 0) >= u]
        for d in alto[::3]: motivo.setdefault(d, "rio alto")
    secos = pd.Series({d: l7.get(d, 99) for d in dias})
    rio_ok = np.array([(rio_d.get(d, 0) if rio_d is not None else 0) < (u or 99) for d in secos.index])
    secos = secos[(secos.values < 3) & rio_ok]
    for mes, q in secos.groupby(secos.index.str[:7]):
        motivo.setdefault(q.index[len(q) // 2], "base seca")
    return motivo


def modis(nombre, caja, OUT, motivo):
    g = grilla(caja)
    epsg, transf, w, h = g
    json.dump({"epsg": epsg, "transform": list(transf)[:6], "ancho": w, "alto": h, "caja": caja,
               "bits": {"1": "MNDWI>0", "2": "MNDWI>0.2", "4": "NIR<0,12 y NDVI<0,1 (agua o barro)", "128": "nube/sombra/sin dato"}},
              open(f"{OUT}/grilla.json", "w"), indent=1)
    cat = pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1")
    os.makedirs(f"{OUT}/img", exist_ok=True)
    meta_f = f"{OUT}/fotos.csv"
    meta = pd.read_csv(meta_f).to_dict("records") if os.path.exists(meta_f) else []
    hechos = {m["id"] for m in meta}
    # se busca por año para no pedir 18.000 escenas de una vez
    anios = sorted({d[:4] for d in motivo})
    total = 0
    for a in anios:
        items = []
        for col in COLECCIONES:
            try:
                items += list(cat.search(collections=[col], bbox=caja, datetime=f"{a}-01-01/{a}-12-31").items())
            except Exception as e:
                log(f"  {col} {a}: {type(e).__name__}")
        if a == anios[0] and items:
            log(f"  activos de MODIS: {sorted(items[0].assets)[:20]}")
        items = [it for it in items if it.datetime.date().isoformat() in motivo]
        for it in items:
            if it.id in hechos: continue
            reg = {"id": it.id, "fecha": it.datetime.isoformat(), "motivo": motivo[it.datetime.date().isoformat()],
                   "satelite": it.properties.get("platform")}
            try:
                b = lambda k, m=Resampling.bilinear: leer(it.assets[k].href, *g, m).astype("float32") * 0.0001
                ver, nir, swir, roj = b("sur_refl_b04"), b("sur_refl_b02"), b("sur_refl_b06"), b("sur_refl_b01")
                st = leer(it.assets["state_1km"].href, *g, Resampling.nearest).astype("uint16")
                malo = ((st & 3) == 1) | ((st & 3) == 2) | ((st & 4) > 0) | (nir <= -0.009) | (ver <= -0.009)
                reg["claro"] = round(1 - float(malo.mean()), 3)
                if reg["claro"] >= 0.5:
                    mndwi = (ver - swir) / np.maximum(ver + swir, 1e-4); ndvi = (nir - roj) / np.maximum(nir + roj, 1e-4)
                    m = (mndwi > 0).astype("uint8") | ((mndwi > 0.2).astype("uint8") << 1) | (((nir < 0.12) & (ndvi < 0.1)).astype("uint8") << 2)
                    m[malo] = 128
                    f = f"{OUT}/img/{it.datetime:%Y%m%d_%H%M}_{(reg['satelite'] or 'x')[:5]}.npz"
                    np.savez_compressed(f, m=m); reg["archivo"] = os.path.basename(f)
            except Exception as e:
                reg["error"] = type(e).__name__
            meta.append(reg); total += 1
        pd.DataFrame(meta).to_csv(meta_f, index=False)
        log(f"    {a}: {len(items)} fotos de dias elegidos; acumuladas {len(meta)}")
    M = pd.DataFrame(meta)
    log(f"  fotos guardadas (al menos mitad despejada): {int(M['archivo'].notna().sum()) if 'archivo' in M else 0} de {len(M)}")


for nombre in CIUDADES:
    caja = CAJAS[nombre]; OUT = f"modis_{slug(nombre)}"; zf = OUT + ".zip"
    os.makedirs(OUT, exist_ok=True)
    log(f"\n===== {nombre} =====")
    ll, rio_d = series(nombre, caja, OUT)
    motivo = dias_elegidos(nombre, ll, rio_d)
    log(f"  dias elegidos: {len(motivo)} -> " + ", ".join(f"{k}: {v}" for k, v in pd.Series(
        [m.split(' +')[0] for m in motivo.values()]).value_counts().items()))
    pd.Series(motivo, name="motivo").to_csv(f"{OUT}/dias_elegidos.csv")
    modis(nombre, caja, OUT, motivo)
    with zipfile.ZipFile(zf, "w", zipfile.ZIP_DEFLATED) as z:
        for raiz, _, archivos in os.walk(OUT):
            for a in archivos: z.write(os.path.join(raiz, a))
    log(f"LISTO -> {zf} {os.path.getsize(zf) / 1e6:.1f} MB")
    try:
        from google.colab import files; files.download(zf)
    except Exception:
        pass
print("\nSi algun zip no se descargo: icono de carpeta a la izquierda -> el zip -> tres puntitos -> Descargar")
