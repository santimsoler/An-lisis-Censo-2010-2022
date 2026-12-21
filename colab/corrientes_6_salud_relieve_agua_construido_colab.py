# ===== CELDA 6 - CORRIENTES: centros de salud del REFES con coordenadas, relieve, agua y superficie construida =====
# Pegar en UNA celda de Colab y ejecutar. Tarda 30 a 60 minutos. Si se corta, volver a ejecutar: saltea lo que ya bajo.
# Al final baja corrientes_salud_relieve.zip (alrededor de 30 MB). Datos:
#  1) REFES: establecimientos de salud publicos de Corrientes ubicados por su direccion (Georef y, si no, OpenStreetMap).
#  2) Relieve: Copernicus DEM 30 m (Agencia Espacial Europea), recortado a cada area urbana.
#  3) Agua: frecuencia con que cada pixel estuvo bajo agua 1984-2021 (JRC Global Surface Water, 30 m).
#  4) Superficie construida 2010 y 2020 (JRC GHSL, 100 m), para medir la expansion urbana.
import subprocess, sys, os, io, time, math, zipfile, requests, urllib3
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "rasterio", "pyproj", "openpyxl"], check=False)
import numpy as np, pandas as pd, rasterio
from rasterio.windows import from_bounds
from rasterio.merge import merge
from pyproj import Transformer
urllib3.disable_warnings()

OUT = "corrientes_salud_relieve"; os.makedirs(OUT, exist_ok=True)
for s in ["dem", "agua", "construido"]: os.makedirs(f"{OUT}/{s}", exist_ok=True)
H = {"User-Agent": "Mozilla/5.0 (investigacion censo Corrientes)"}
def log(m): print(m, flush=True)
def bajar(url, intentos=3, **kw):
    for u in [url, url.replace("http://", "https://")]:
        for i in range(intentos):
            try:
                r = requests.get(u, headers=H, timeout=900, verify=("salud.gob.ar" not in u), **kw)
                if r.status_code == 200 and len(r.content) > 1000: return r
                log(f"  {r.status_code} {u[:110]}")
            except Exception as e:
                log(f"  error {type(e).__name__} {u[:110]}")
            time.sleep(5 * (i + 1))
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

# ---------- 1) REFES publico con coordenadas
log("1) REFES")
f_refes = f"{OUT}/refes_publicos_ubicados.csv"
if not os.path.exists(f_refes):
    URLS = ["http://datos.salud.gob.ar/dataset/336cf4d9-447a-44c4-8e34-0ba1fc293d55/resource/5d5710df-cf3f-4d91-b9c5-aecab1e06018/download/establecimientos-asistenciales-asentados-registro-federal-refes-20241227.xlsx",
            "http://datos.salud.gob.ar/dataset/336cf4d9-447a-44c4-8e34-0ba1fc293d55/resource/5421da9d-007b-46e6-8a24-02e08ce5c8b0/download/establecimientos-asistenciales-asentados-registro-federal-refes-20220404.xlsx"]
    d = None
    for u in URLS:
        r = bajar(u)
        if r is not None:
            d = pd.read_excel(io.BytesIO(r.content)); break
    d.columns = [c.upper() for c in d.columns]
    d = d[d.PROVINCIA_NOMBRE.astype(str).str.upper().str.contains("CORRIENTES")]
    d = d[~d.ORIGEN_FINANCIAMIENTO.astype(str).str.contains("rivad", case=False)].reset_index(drop=True)
    log(f"  {len(d)} establecimientos publicos")
    d["lon"] = np.nan; d["lat"] = np.nan; d["metodo"] = ""
    for i, f in d.iterrows():
        dom, loc, dep = str(f.DOMICILIO), str(f.LOCALIDAD_NOMBRE), str(f.DEPARTAMENTO_NOMBRE)
        # a) Georef: calle y altura
        if any(ch.isdigit() for ch in dom):
            try:
                r = requests.get("https://apis.datos.gob.ar/georef/api/direcciones", headers=H, timeout=60,
                                 params={"direccion": dom, "provincia": "18", "departamento": dep, "localidad": loc, "max": 1})
                x = r.json().get("direcciones", []) if r.status_code == 200 else []
                if x and x[0].get("ubicacion", {}).get("lat") is not None:
                    d.loc[i, ["lon", "lat", "metodo"]] = [x[0]["ubicacion"]["lon"], x[0]["ubicacion"]["lat"], "georef"]
                    continue
            except Exception:
                pass
        # b) OpenStreetMap (Nominatim): por nombre y por direccion; un pedido por segundo
        for q in [f"{f.ESTABLECIMIENTO_NOMBRE}, {loc}, Corrientes, Argentina", f"{dom}, {loc}, Corrientes, Argentina"]:
            try:
                time.sleep(1.1)
                r = requests.get("https://nominatim.openstreetmap.org/search", headers=H, timeout=60,
                                 params={"q": q, "format": "json", "limit": 1, "countrycodes": "ar"})
                x = r.json() if r.status_code == 200 else []
                if x:
                    d.loc[i, ["lon", "lat", "metodo"]] = [float(x[0]["lon"]), float(x[0]["lat"]), "osm " + ("nombre" if q.startswith(str(f.ESTABLECIMIENTO_NOMBRE)) else "direccion")]
                    break
            except Exception:
                pass
        if i % 25 == 0: log(f"  {i}/{len(d)}")
    d.to_csv(f_refes, index=False)
    log(f"  ubicados: {d.lon.notna().sum()} de {len(d)}; {d.metodo.value_counts().to_dict()}")

# ---------- 2) Relieve: Copernicus DEM 30 m (COG, se lee solo la ventana de cada area)
log("2) relieve")
def dem_tiles(b):
    for la in range(math.floor(b[1]), math.floor(b[3]) + 1):
        for lo in range(math.floor(b[0]), math.floor(b[2]) + 1):
            n = f"Copernicus_DSM_COG_10_{'S' if la < 0 else 'N'}{abs(la):02d}_00_{'W' if lo < 0 else 'E'}{abs(lo):03d}_00_DEM"
            yield f"/vsicurl/https://copernicus-dem-30m.s3.amazonaws.com/{n}/{n}.tif"
MEM = []   # archivos en memoria (tienen que seguir abiertos hasta el merge)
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
for cod, b in AREAS.items():
    f = f"{OUT}/dem/dem_{cod}.tif"
    if not os.path.exists(f) and recorte(list(dem_tiles(b)), b, f): log(f"  dem {cod}")

# ---------- 3) Agua: JRC Global Surface Water, ocurrencia 1984-2021 (mosaicos de 10 grados)
log("3) agua")
os.makedirs("gsw", exist_ok=True)
for t in ["60W_20S", "60W_30S"]:
    f = f"gsw/occurrence_{t}.tif"
    if not os.path.exists(f):
        r = bajar(f"https://storage.googleapis.com/global-surface-water/downloads2021/occurrence/occurrence_{t}v1_4_2021.tif")
        if r is not None: open(f, "wb").write(r.content); log(f"  {t} {len(r.content)/1e6:.0f} MB")
for cod, b in AREAS.items():
    f = f"{OUT}/agua/agua_{cod}.tif"
    if not os.path.exists(f):
        fu = [f"gsw/occurrence_{t}.tif" for t in ["60W_20S", "60W_30S"] if os.path.exists(f"gsw/occurrence_{t}.tif")]
        if recorte(fu, b, f, nodata=0): log(f"  agua {cod}")

# ---------- 4) Superficie construida 2010 y 2020: JRC GHSL GHS-BUILT-S R2023A, 100 m, Mollweide (mosaicos de 1.000 km)
log("4) superficie construida")
os.makedirs("ghsl", exist_ok=True)
moll = Transformer.from_crs(4326, "ESRI:54009", always_xy=True)
def tiles_moll(b):
    xs, ys = moll.transform([b[0], b[2], b[0], b[2]], [b[1], b[1], b[3], b[3]])
    cs = {int((x + 18041000) // 1000000) + 1 for x in xs}; rs = {int((9000000 - y) // 1000000) + 1 for y in ys}
    return {(r, c) for r in rs for c in cs}
necesarias = set().union(*[tiles_moll(b) for b in AREAS.values()])
log(f"  mosaicos: {sorted(necesarias)}")
for anio in [2010, 2020]:
    for r_, c_ in sorted(necesarias):
        n = f"GHS_BUILT_S_E{anio}_GLOBE_R2023A_54009_100_V1_0_R{r_}_C{c_}"
        f = f"ghsl/{n}.tif"
        if os.path.exists(f): continue
        u = (f"https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/GHSL/GHS_BUILT_S_GLOBE_R2023A/"
             f"GHS_BUILT_S_E{anio}_GLOBE_R2023A_54009_100/V1-0/tiles/{n}.zip")
        r = bajar(u)
        if r is None: continue
        z = zipfile.ZipFile(io.BytesIO(r.content))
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

# ---------- zip
zf = "corrientes_salud_relieve.zip"
with zipfile.ZipFile(zf, "w", zipfile.ZIP_DEFLATED) as z:
    for raiz, _, archivos in os.walk(OUT):
        for a in archivos: z.write(os.path.join(raiz, a))
log(f"listo: {zf} {os.path.getsize(zf)/1e6:.1f} MB")
for s in ["dem", "agua", "construido"]: log(f"  {s}: {len(os.listdir(f'{OUT}/{s}'))} archivos (esperados {44 if s != 'construido' else 88})")
try:
    from google.colab import files; files.download(zf)
except Exception:
    pass
