# ===== CELDA 13 - CORRIENTES: CUANDO SE POBLO CADA BARRIO, CON LANDSAT AÑO POR AÑO (1985-2026) =====
# Reemplaza a la superficie construida del JRC (GHSL), que no se deja bajar desde Colab.
# Por año arma una imagen "típica" (mediana de las fotos más despejadas) de verde (NDVI) y de techo/suelo (NDBI) a 30 m.
# Cuando un lote de campo se puebla, baja el verde y sube el NDBI: con eso se fecha cada barrio.
# Por defecto hace Goya; para Capital poner CIUDADES = ["Corrientes"]. Tarda 30 a 60 minutos por ciudad.
# Si se corta, volver a ejecutar: saltea los años ya hechos. Al final baja urbanizacion_landsat_<ciudad>.zip al celular.
# Sin cuentas ni claves (Microsoft Planetary Computer).
import subprocess, sys
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pystac-client", "planetary-computer", "rasterio"], check=False)
import os, json, time, zipfile, math
import numpy as np, rasterio
from rasterio.vrt import WarpedVRT
from rasterio.transform import from_origin
from rasterio.enums import Resampling
import pystac_client, planetary_computer
from pyproj import Transformer

CIUDADES = globals().get("CIUDADES", ["Goya"])
ANIOS = range(1985, 2027)
FOTOS_POR_ANIO = 8              # las más despejadas de cada año
NUBES_MAX = 30
CAJAS = {   # oeste, sur, este, norte
    "Corrientes": (-58.8722, -27.5689, -58.6481, -27.3906),
    "Goya": (-59.3730, -29.2522, -59.1802, -29.0885),
}
def log(m): print(m, flush=True)


def grilla(caja):
    o, s_, e, n = caja
    epsg = 32700 + int(((o + e) / 2 + 180) // 6) + 1
    tr = Transformer.from_crs(4326, epsg, always_xy=True)
    xs, ys = tr.transform([o, e, o, e], [s_, s_, n, n])
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    return epsg, from_origin(x0, y1, 30, 30), int(math.ceil((x1 - x0) / 30)), int(math.ceil((y1 - y0) / 30))


def leer(href, epsg, transf, w, h, metodo):
    for intento in range(3):
        try:
            with rasterio.open(planetary_computer.sign(href)) as src, WarpedVRT(
                    src, crs=f"EPSG:{epsg}", transform=transf, width=w, height=h, resampling=metodo) as v:
                return v.read(1)
        except Exception:
            if intento == 2: raise
            time.sleep(5 * (intento + 1))


def anio(cat, caja, g, a, OUT):
    f = f"{OUT}/anio_{a}.npz"
    if os.path.exists(f): return
    q = {"eo:cloud_cover": {"lt": NUBES_MAX}, "platform": {"in": ["landsat-4", "landsat-5", "landsat-7", "landsat-8", "landsat-9"]}}
    its = list(cat.search(collections=["landsat-c2-l2"], bbox=caja, datetime=f"{a}-01-01/{a}-12-31", query=q).items())
    # Landsat 7 después de mayo de 2003 tiene franjas sin dato: se usa solo si no hay otro
    its.sort(key=lambda it: (it.properties["platform"] == "landsat-7" and it.datetime.year >= 2003, it.properties["eo:cloud_cover"]))
    nd, nb, usadas = [], [], []
    for it in its:
        if len(nd) >= FOTOS_POR_ANIO: break
        try:
            qa = leer(it.assets["qa_pixel"].href, *g, Resampling.nearest).astype("uint16")
            malo = (qa == 0) | ((qa & 1) > 0) | ((qa & 2) > 0) | ((qa & 8) > 0) | ((qa & 16) > 0) | ((qa & 128) > 0)
            if malo.mean() > 0.4: continue
            b = {k: leer(it.assets[k].href, *g, Resampling.bilinear).astype("float32") * 0.0000275 - 0.2
                 for k in ["red", "nir08", "swir16"]}
        except Exception as e:
            log(f"    {it.id}: {type(e).__name__}"); continue
        malo |= (b["red"] <= -0.19) | (b["nir08"] <= -0.19) | (b["swir16"] <= -0.19)
        ndvi = (b["nir08"] - b["red"]) / np.maximum(b["nir08"] + b["red"], 1e-4)
        ndbi = (b["swir16"] - b["nir08"]) / np.maximum(b["swir16"] + b["nir08"], 1e-4)
        ndvi[malo] = np.nan; ndbi[malo] = np.nan
        nd.append(ndvi); nb.append(ndbi); usadas.append(f"{it.datetime:%Y-%m-%d} {it.properties['platform']}")
    if not nd:
        log(f"  {a}: sin fotos útiles"); return
    with np.errstate(all="ignore"):
        mv, mb = np.nanmedian(np.stack(nd), 0), np.nanmedian(np.stack(nb), 0)
        n = np.isfinite(np.stack(nd)).sum(0).astype("uint8")
    a8 = lambda x: np.where(np.isfinite(x), np.clip(np.round(x * 100), -100, 100), -128).astype("int8")
    np.savez_compressed(f, ndvi=a8(mv), ndbi=a8(mb), n=n, fotos=np.array(usadas))
    log(f"  {a}: {len(nd)} fotos ({', '.join(usadas[:3])}{'...' if len(usadas) > 3 else ''})")


cat = pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1")
for nombre in CIUDADES:
    caja = CAJAS[nombre]; OUT = f"urbanizacion_landsat_{nombre.lower()}"; os.makedirs(OUT, exist_ok=True)
    g = grilla(caja); epsg, transf, w, h = g
    json.dump({"epsg": epsg, "transform": list(transf)[:6], "ancho": w, "alto": h, "caja": caja,
               "valores": "ndvi y ndbi x100 (int8, -128 sin dato); n = fotos válidas por píxel"},
              open(f"{OUT}/grilla.json", "w"), indent=1)
    log(f"{nombre}: grilla {w}x{h} a 30 m")
    for a in ANIOS:
        try:
            anio(cat, caja, g, a, OUT)
        except Exception as e:
            log(f"  {a}: error {type(e).__name__}")
    zf = f"{OUT}.zip"
    with zipfile.ZipFile(zf, "w", zipfile.ZIP_DEFLATED) as z:
        for x in os.listdir(OUT): z.write(f"{OUT}/{x}")
    log(f"LISTO -> {zf} {os.path.getsize(zf)/1e6:.1f} MB, {len([x for x in os.listdir(OUT) if x.startswith('anio_')])} años")
    try:
        from google.colab import files; files.download(zf)
    except Exception:
        pass
