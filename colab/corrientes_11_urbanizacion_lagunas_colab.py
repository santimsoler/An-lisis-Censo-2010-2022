# ===== CELDA 11 - CORRIENTES: CUANDO SE URBANIZO CADA LUGAR Y QUE LAGUNAS SE PERDIERON (1975-2020) =====
# Pegar en UNA celda de Colab y ejecutar. Tarda 20 a 40 minutos. Si se corta, volver a ejecutar: saltea lo que ya bajo.
# Al final baja corrientes_urbanizacion_lagunas.zip. Para cada una de las 44 areas urbanas:
#  1) Superficie construida cada 5 anos, 1975 a 2020 (JRC GHSL, 100 m): cuando se construyo cada parte de la ciudad.
#  2) Transiciones del agua 1984-2021 (JRC Global Surface Water, 30 m): lagunas y banados que se perdieron o aparecieron.
import subprocess, sys, os, io, time, zipfile, requests
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "rasterio", "pyproj"], check=False)
import numpy as np, rasterio
from rasterio.windows import from_bounds
from rasterio.merge import merge
from pyproj import Transformer

OUT = "corrientes_urbanizacion_lagunas"
for s_ in ["construido", "agua_transiciones"]: os.makedirs(f"{OUT}/{s_}", exist_ok=True)
H = {"User-Agent": "Mozilla/5.0 (investigacion censo Corrientes)"}
H2 = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
      "Accept": "application/zip,application/octet-stream,*/*", "Referer": "https://human-settlement.emergency.copernicus.eu/download.php"}
SOLO_CONSTRUIDO = globals().get("SOLO_CONSTRUIDO", False)   # True: saltea las transiciones del agua (ya bajadas)
def log(m): print(m, flush=True)
def bajar(url, intentos=3):
    for i in range(intentos):
        try:
            r = requests.get(url, headers=H, timeout=1800)
            if r.status_code == 200 and len(r.content) > 1000: return r
            log(f"  {r.status_code} {url[:110]}")
        except Exception as e:
            log(f"  error {type(e).__name__} {url[:110]}")
        time.sleep(10 * (i + 1))
    return None

# recuadro (lon/lat) de cada area urbana, con 3 km de margen
AREAS = {
    18007010: (-59.091, -28.565, -58.997, -28.456),  # Bella Vista
    18021020: (-58.887, -27.585, -58.679, -27.390),  # Corrientes
    18021040: (-58.798, -27.620, -58.702, -27.527),  # Riachuelo
    18028020: (-58.167, -28.304, -58.078, -28.220),  # Santa Rosa
    18028010: (-57.930, -28.430, -57.847, -28.355),  # Concepción del Yaguareté Corá
    18035020: (-58.118, -29.842, -58.001, -29.740),  # Curuzú Cuatiá
    18035030: (-58.651, -29.380, -58.560, -29.295),  # Perugorría
    18042020: (-58.851, -27.997, -58.755, -27.907),  # Empedrado
    18049010: (-59.569, -30.073, -59.475, -29.962),  # Esquina
    18049020: (-59.425, -30.255, -59.335, -30.188),  # Pueblo Libertador
    18056010: (-56.593, -29.145, -56.490, -29.050),  # Alvear
    18063030: (-57.671, -27.790, -57.579, -27.710),  # Nuestra Señora del Rosario de Caá Catí
    18063010: (-57.378, -27.477, -57.295, -27.392),  # Itá Ibaté
    18070020: (-59.325, -29.210, -59.195, -29.072),  # Goya
    18077010: (-58.293, -27.319, -58.202, -27.236),  # Itatí
    18084020: (-56.767, -27.653, -56.631, -27.530),  # Ituzaingó
    18084010: (-55.861, -27.949, -55.786, -27.877),  # Colonia Liebig
    18084040: (-55.934, -27.782, -55.858, -27.711),  # San Carlos
    18091040: (-59.147, -29.027, -59.057, -28.941),  # Santa Lucía
    18091030: (-59.222, -29.070, -59.142, -28.990),  # Lavalle
    18091020: (-58.976, -28.947, -58.898, -28.877),  # Gobernador Martínez
    18098010: (-58.274, -28.088, -58.185, -28.003),  # Mburucuyá
    18105030: (-58.128, -29.233, -57.999, -29.129),  # Mercedes
    18105020: (-58.235, -29.416, -58.155, -29.338),  # Mariano Indalecio Loza (Estación Justino Solari)
    18112050: (-57.696, -30.300, -57.591, -30.179),  # Monte Caseros
    18112040: (-58.012, -30.655, -57.924, -30.580),  # Mocoretá
    18112030: (-57.892, -30.453, -57.821, -30.381),  # Juan Pujol
    18119030: (-57.175, -29.773, -57.043, -29.653),  # Paso de los Libres
    18126010: (-58.689, -28.303, -58.582, -28.205),  # Saladas
    18126020: (-58.808, -28.173, -58.732, -28.088),  # San Lorenzo
    18133020: (-58.635, -27.367, -58.506, -27.273),  # Paso de la Patria
    18133030: (-58.552, -27.412, -58.470, -27.333),  # San Cosme
    18133040: (-58.709, -27.506, -58.610, -27.413),  # Santa Ana de los Guácaras
    18140010: (-58.603, -27.553, -58.512, -27.466),  # San Luis del Palmar
    18147030: (-56.690, -29.215, -56.599, -29.134),  # La Cruz
    18147040: (-56.859, -29.510, -56.778, -29.430),  # Yapeyú
    18154020: (-57.632, -28.036, -57.549, -27.956),  # San Miguel
    18154010: (-57.315, -27.808, -57.237, -27.730),  # Loreto
    18161050: (-58.759, -28.620, -58.666, -28.534),  # San Roque
    18161010: (-58.614, -29.001, -58.534, -28.918),  # Chavarría
    18161030: (-58.870, -28.881, -58.790, -28.804),  # 9 de Julio
    18168030: (-56.071, -28.095, -55.973, -28.007),  # Gobernador Ingeniero Valentín Virasoro
    18168040: (-56.112, -28.600, -55.984, -28.497),  # Santo Tomé
    18175010: (-58.834, -30.129, -58.745, -30.039),  # Sauce
}


MEM = []   # los archivos en memoria tienen que seguir abiertos hasta el merge
def recorte(fuentes, b, salida, nodata=None):
    partes = []
    for u in fuentes:
        try:
            src = rasterio.open(u)
            w = from_bounds(*b, transform=src.transform).round_offsets().round_lengths()
            a = src.read(1, window=w, boundless=True, fill_value=nodata if nodata is not None else 0)
            if a.size == 0: continue
            prof = src.profile.copy()
            prof.update(driver="GTiff", height=a.shape[0], width=a.shape[1], transform=src.window_transform(w), compress="deflate")
            for k in ["tiled", "blockxsize", "blockysize", "interleave"]: prof.pop(k, None)
            m = rasterio.MemoryFile(); MEM.append(m)
            with m.open(**prof) as dst: dst.write(a, 1)
            partes.append(m.open())
        except Exception as e:
            log(f"  sin {u[-60:]}: {type(e).__name__}")
    if not partes: return False
    a, t = merge(partes, bounds=b)
    prof = partes[0].profile.copy(); prof.update(height=a.shape[1], width=a.shape[2], transform=t, compress="deflate")
    with rasterio.open(salida, "w", **prof) as dst: dst.write(a)
    for p_ in partes: p_.close()
    return True

# ---------- 1) Agua: transiciones 1984-2021 (permanente perdida, estacional perdida, nueva, etc.)
log("1) transiciones del agua" + (" (salteadas)" if SOLO_CONSTRUIDO else ""))
os.makedirs("gsw", exist_ok=True)
for t in ([] if SOLO_CONSTRUIDO else ["60W_20S", "60W_30S"]):
    f = f"gsw/transitions_{t}.tif"
    if os.path.exists(f):
        log(f"  {t} ya estaba ({os.path.getsize(f)/1e6:.0f} MB)"); continue
    r = bajar(f"https://storage.googleapis.com/global-surface-water/downloads2021/transitions/transitions_{t}v1_4_2021.tif")
    if r is not None: open(f, "wb").write(r.content); log(f"  {t} {len(r.content)/1e6:.0f} MB")
    else: log(f"  {t}: no se pudo bajar")
for cod, b in ({} if SOLO_CONSTRUIDO else AREAS).items():
    f = f"{OUT}/agua_transiciones/transiciones_{cod}.tif"
    if not os.path.exists(f):
        fu = [f"gsw/transitions_{t}.tif" for t in ["60W_20S", "60W_30S"] if os.path.exists(f"gsw/transitions_{t}.tif")]
        if fu and recorte(fu, b, f, nodata=0): log(f"  transiciones {cod}")
if not SOLO_CONSTRUIDO: log(f"  transiciones recortadas: {len(os.listdir(f'{OUT}/agua_transiciones'))} de {len(AREAS)}")

# ---------- 2) Superficie construida cada 5 anos (GHSL R2023A, 100 m, Mollweide). 2010 y 2020 ya estan de la celda 6.
log("2) superficie construida 1975-2020")
os.makedirs("ghsl", exist_ok=True)
moll = Transformer.from_crs(4326, "ESRI:54009", always_xy=True)
def tiles_moll(b):
    xs, ys = moll.transform([b[0], b[2], b[0], b[2]], [b[1], b[1], b[3], b[3]])
    cs = {int((x + 18041000) // 1000000) + 1 for x in xs}; rs = {int((9000000 - y) // 1000000) + 1 for y in ys}
    return {(r, c) for r in rs for c in cs}
necesarias = set().union(*[tiles_moll(b) for b in AREAS.values()])
log(f"  mosaicos: {sorted(necesarias)}")
for anio in [1975, 1980, 1985, 1990, 1995, 2000, 2005, 2015]:
    for r_, c_ in sorted(necesarias):
        n = f"GHS_BUILT_S_E{anio}_GLOBE_R2023A_54009_100_V1_0_R{r_}_C{c_}"
        f = f"ghsl/{n}.tif"
        if os.path.exists(f): continue
        camino = (f"ftp/jrc-opendata/GHSL/GHS_BUILT_S_GLOBE_R2023A/"
                  f"GHS_BUILT_S_E{anio}_GLOBE_R2023A_54009_100/V1-0/tiles/{n}.zip")
        z = None
        # el servidor a veces devuelve una página web en vez del zip: se prueba con otro navegador y con el servidor viejo
        for host, hd in [("https://jeodpp.jrc.ec.europa.eu/", H2), ("https://cidportal.jrc.ec.europa.eu/", H2),
                         ("https://jeodpp.jrc.ec.europa.eu/", H), ("https://cidportal.jrc.ec.europa.eu/", H)]:
            try:
                r = requests.get(host + camino, headers=hd, timeout=900, allow_redirects=True)
            except Exception as e:
                log(f"  {anio} {host[8:20]}: error {type(e).__name__}"); continue
            if zipfile.is_zipfile(io.BytesIO(r.content)):
                z = zipfile.ZipFile(io.BytesIO(r.content)); break
            import re as _re
            t = _re.search(rb"<title>(.*?)</title>", r.content, _re.S)
            log(f"  {anio} {host[8:20]}: no es zip (estado {r.status_code}, url final {r.url[:90]}, título {t.group(1)[:80].strip() if t else b'-'!r})")
            time.sleep(15)
        if z is None:
            log(f"  {anio}: no se pudo bajar {n}"); continue
        tif = [x for x in z.namelist() if x.endswith(".tif")][0]
        open(f, "wb").write(z.read(tif)); log(f"  {n}")
    for cod, b in AREAS.items():
        f = f"{OUT}/construido/construido{anio}_{cod}.tif"
        if os.path.exists(f): continue
        xs, ys = moll.transform([b[0], b[2], b[0], b[2]], [b[1], b[1], b[3], b[3]])
        bm = (min(xs), min(ys), max(xs), max(ys))
        fu = [f"ghsl/GHS_BUILT_S_E{anio}_GLOBE_R2023A_54009_100_V1_0_R{r_}_C{c_}.tif" for r_, c_ in sorted(tiles_moll(b))]
        fu = [x for x in fu if os.path.exists(x)]
        if fu and recorte(fu, bm, f): log(f"  construido {anio} {cod}")
    for x in [f"ghsl/GHS_BUILT_S_E{anio}_GLOBE_R2023A_54009_100_V1_0_R{r_}_C{c_}.tif" for r_, c_ in necesarias]:
        if os.path.exists(x): os.remove(x)          # libera disco: cada mosaico pesa cientos de MB

zf = "corrientes_construido_1975_2015.zip" if SOLO_CONSTRUIDO else "corrientes_urbanizacion_lagunas.zip"
with zipfile.ZipFile(zf, "w", zipfile.ZIP_DEFLATED) as z:
    for raiz, _, archivos in os.walk(OUT):
        for a in archivos: z.write(os.path.join(raiz, a))
log(f"LISTO -> {zf} {os.path.getsize(zf)/1e6:.1f} MB")
for s_ in ["construido", "agua_transiciones"]: log(f"  {s_}: {len(os.listdir(f'{OUT}/{s_}'))} archivos (esperados {352 if s_ == 'construido' else 44})")
try:
    from google.colab import files; files.download(zf)
except Exception:
    pass
