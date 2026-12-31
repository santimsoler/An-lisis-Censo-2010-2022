# ===== CELDA 14 - GOYA: TODAS LAS FOTOS DE LAS CRECIDAS GRANDES (1977-2026), TAMBIEN LAS NUBLADAS Y LAS MAS VIEJAS =====
# La celda 9 solo bajó Landsat desde 1984, con menos de 80% de nubes en la escena. Esta celda busca, en cada crecida grande,
# todas las escenas que haya, aunque la escena esté muy nublada (puede que justo la ciudad se vea), y suma:
#   - Landsat 4 y 5 TM desde agosto de 1982 (crecida 1982-83),
#   - Landsat 1 a 5 MSS desde 1972 (60 m, sin infrarrojo medio: el agua se mide con verde vs. infrarrojo cercano).
# Además, por cada crecida, unas fotos de días secos con el río bajo del mismo satélite, para comparar.
# Imprime cuántas escenas hay por crecida, aunque no se vean. Tarda 20 a 40 minutos. Si se corta, volver a ejecutar.
# Al final baja crecidas_goya.zip al celular. Sin cuentas ni claves (Microsoft Planetary Computer).
import subprocess, sys
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pystac-client", "planetary-computer", "rasterio"], check=False)
import os, json, time, zipfile, math, datetime as dt
import numpy as np, pandas as pd, rasterio
from rasterio.vrt import WarpedVRT
from rasterio.transform import from_origin
from rasterio.enums import Resampling
import pystac_client, planetary_computer
from pyproj import Transformer

CAJA = (-59.3730, -29.2522, -59.1802, -29.0885)          # Goya, oeste, sur, este, norte
CRECIDAS = globals().get("CRECIDAS_SOLO") or {          # río del INA en Goya: picos de 6,4 m o más
    "1977": ("1977-01-01", "1977-07-31"),
    "1982-83": ("1982-08-01", "1983-09-30"),
    "1990": ("1989-12-15", "1990-04-15"),
    "1992": ("1992-04-01", "1992-08-31"),
    "1997-98": ("1997-11-01", "1998-07-31"),
    "2015-16": ("2015-11-15", "2016-03-15"),
    "2026": ("2026-11-01", dt.date.today().isoformat()),
}
CLARO_MIN = globals().get("CLARO_MIN", 0.30)   # se guarda si al menos 30% de la ciudad se ve (0 = todas)
SECAS_POR_CRECIDA = 3           # fotos secas de referencia por crecida y tipo de sensor (año anterior o posterior)
OUT = globals().get("SALIDA", "crecidas_goya"); os.makedirs(f"{OUT}/img", exist_ok=True)
def log(m): print(m, flush=True)

o, s_, e, n = CAJA
EPSG = 32700 + int(((o + e) / 2 + 180) // 6) + 1
tr = Transformer.from_crs(4326, EPSG, always_xy=True)
xs, ys = tr.transform([o, e, o, e], [s_, s_, n, n])
TRF = from_origin(min(xs), max(ys), 30, 30); W = int(math.ceil((max(xs) - min(xs)) / 30)); H = int(math.ceil((max(ys) - min(ys)) / 30))
json.dump({"epsg": EPSG, "transform": list(TRF)[:6], "ancho": W, "alto": H, "caja": CAJA,
           "valores": "i = índice de agua x100 (int8; MNDWI en TM/ETM+/OLI, NDWI verde-NIR en MSS); -128 nube o sin dato"},
          open(f"{OUT}/grilla.json", "w"), indent=1)


def leer(href, metodo):
    for intento in range(3):
        try:
            with rasterio.open(planetary_computer.sign(href)) as src, WarpedVRT(
                    src, crs=f"EPSG:{EPSG}", transform=TRF, width=W, height=H, resampling=metodo) as v:
                return v.read(1), v.nodata
        except Exception:
            if intento == 2: raise
            time.sleep(5 * (intento + 1))


def asset(it, nombres):
    for k in nombres:
        if k in it.assets: return it.assets[k].href
    for k, a in it.assets.items():           # por nombre común de banda
        for b in a.extra_fields.get("eo:bands", []):
            if b.get("common_name") in nombres: return a.href
    return None


def indice(col, it):
    qa, _ = leer(asset(it, ["qa_pixel", "QA_PIXEL"]), Resampling.nearest); qa = qa.astype("uint16")
    malo = (qa == 0) | ((qa & 1) > 0) | ((qa & 8) > 0)
    if col == "landsat-c2-l2":
        malo |= ((qa & 2) > 0) | ((qa & 16) > 0)
        g = leer(it.assets["green"].href, Resampling.bilinear)[0].astype("float32") * 0.0000275 - 0.2
        sw = leer(it.assets["swir16"].href, Resampling.bilinear)[0].astype("float32") * 0.0000275 - 0.2
        malo |= (g <= -0.19) | (sw <= -0.19)
        ix = (g - sw) / np.maximum(np.abs(g + sw), 1e-4)
    else:                                      # MSS nivel 1: números digitales; el índice se calibra después con el Paraná
        g = leer(asset(it, ["green", "B4", "B1"]), Resampling.bilinear)[0].astype("float32")
        ni = leer(asset(it, ["nir08", "B6", "B3"]), Resampling.bilinear)[0].astype("float32")
        malo |= (g <= 0) | (ni <= 0)
        ix = (g - ni) / np.maximum(g + ni, 1e-4)
    i8 = np.clip(np.round(ix * 100), -100, 100).astype("int8"); i8[malo] = -128
    return i8, 1 - malo.mean()


cat = pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1")
def buscar(col, desde, hasta):
    q = {}
    if col == "landsat-c2-l2":
        q["platform"] = {"in": ["landsat-4", "landsat-5", "landsat-7", "landsat-8", "landsat-9"]}
    try:
        return list(cat.search(collections=[col], bbox=CAJA, datetime=f"{desde}/{hasta}", query=q or None).items())
    except Exception as ex:
        log(f"    búsqueda {col} {desde}: {type(ex).__name__}"); return []


meta_f = f"{OUT}/fotos.csv"
meta = pd.read_csv(meta_f).to_dict("records") if os.path.exists(meta_f) else []
hechos = {m["id"] for m in meta}
def guardar(col, it, crecida, tipo):
    if it.id in hechos: return
    reg = {"id": it.id, "fecha": it.datetime.isoformat(), "satelite": it.properties.get("platform"),
           "sensor": "MSS" if col == "landsat-c2-l1" else "TM/OLI", "nubes_escena": it.properties.get("eo:cloud_cover"),
           "crecida": crecida, "tipo": tipo}
    try:
        i8, claro = indice(col, it); reg["claro_ciudad"] = round(float(claro), 3)
        if claro >= CLARO_MIN and claro > 0.01:
            f = f"{it.datetime:%Y%m%d_%H%M%S}_{reg['sensor'].replace('/', '')}_{it.id[-12:]}.npz"
            np.savez_compressed(f"{OUT}/img/{f}", i=i8); reg["archivo"] = f
    except Exception as ex:
        reg["error"] = type(ex).__name__
    meta.append(reg); hechos.add(it.id)
    pd.DataFrame(meta).to_csv(meta_f, index=False)
    log(f"    {it.datetime:%Y-%m-%d} {reg['satelite']} {reg['sensor']} nubes escena {reg['nubes_escena']}: "
        f"ciudad despejada {reg.get('claro_ciudad', '-')}{' -> guardada' if reg.get('archivo') else ''}")


for nombre, (d0, d1) in CRECIDAS.items():
    log(f"\n== crecida {nombre} ({d0} a {d1})")
    for col in ["landsat-c2-l2", "landsat-c2-l1"]:
        if col == "landsat-c2-l1" and d0 > "1993": continue
        its = buscar(col, d0, d1)
        log(f"  {col}: {len(its)} escenas en total (con cualquier nubosidad)")
        for it in sorted(its, key=lambda x: x.datetime):
            guardar(col, it, nombre, "crecida")
        # fotos secas de referencia: el año anterior y el posterior, las menos nubladas
        a0 = int(d0[:4])
        ref = [it for it in buscar(col, f"{a0 - 1}-06-01", f"{a0 - 1}-11-30") + buscar(col, f"{int(d1[:4]) + 1}-06-01", f"{int(d1[:4]) + 1}-11-30")
               if it.properties.get("eo:cloud_cover", 100) < 20]
        for it in sorted(ref, key=lambda x: x.properties.get("eo:cloud_cover", 100))[:SECAS_POR_CRECIDA]:
            guardar(col, it, nombre, "referencia seca")

M = pd.DataFrame(meta)
if len(M):
    M["guardada"] = M.get("archivo", pd.Series(index=M.index)).notna()
    log("\nResumen por crecida (escenas / guardadas con la ciudad visible):")
    log(M.groupby(["crecida", "tipo", "sensor"]).agg(escenas=("id", "size"), guardadas=("guardada", "sum")).to_string())
zf = f"{OUT}.zip"
with zipfile.ZipFile(zf, "w", zipfile.ZIP_DEFLATED) as z:
    for raiz, _, archivos in os.walk(OUT):
        for a in archivos: z.write(os.path.join(raiz, a))
log(f"LISTO -> {zf} {os.path.getsize(zf)/1e6:.1f} MB")
try:
    from google.colab import files; files.download(zf)
except Exception:
    pass
