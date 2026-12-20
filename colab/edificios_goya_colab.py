# ===== CELDA COLAB 3: todas las construcciones (techos) del departamento Goya =====
# Fuente: Microsoft Global ML Building Footprints (deteccion por imagenes satelitales, licencia ODbL).
# Guarda el centro y la superficie de cada construccion -> goya_edificios.zip para subir al chat.
import io, gzip, json, math, os, zipfile, requests, pandas as pd

W, S, E, N = -60.05, -29.95, -58.55, -28.75        # dpto Goya con margen
H = {"User-Agent": "Mozilla/5.0 (investigacion censo Goya)"}

def quadkey(lon, lat, z=9):
    x = int((lon + 180) / 360 * 2 ** z)
    s = math.sin(math.radians(lat))
    y = int((0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * 2 ** z)
    q = ""
    for i in range(z, 0, -1):
        d = 0; m = 1 << (i - 1)
        if x & m: d += 1
        if y & m: d += 2
        q += str(d)
    return q

# quadkeys (zoom 9) que cubren el rectangulo
qks = set()
paso = 0.05
lat = S
while lat <= N + paso:
    lon = W
    while lon <= E + paso:
        qks.add(quadkey(min(lon, E), min(lat, N)))
        lon += paso
    lat += paso
print("quadkeys:", sorted(qks))

links = pd.read_csv("https://minedbuildings.z5.web.core.windows.net/global-buildings/dataset-links.csv", dtype=str)
sel = links[(links.Location == "Argentina") & (links.QuadKey.isin(qks))]
print("archivos a bajar:", len(sel), "| tamano total aprox:", sel.get("Size", pd.Series(dtype=str)).tolist())

filas = []
for _, f in sel.iterrows():
    r = requests.get(f.Url, headers=H, timeout=600)
    r.raise_for_status()
    n0 = len(filas)
    with gzip.open(io.BytesIO(r.content), "rt") as g:
        for linea in g:
            o = json.loads(linea)
            geom = o.get("geometry", o)
            anillo = geom["coordinates"][0]
            xs = [p[0] for p in anillo]; ys = [p[1] for p in anillo]
            cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
            if not (W <= cx <= E and S <= cy <= N):
                continue
            # superficie aproximada en m2 (formula del poligono en grados -> metros)
            kx = 111320 * math.cos(math.radians(cy)); ky = 110540
            a = 0.0
            for (x1, y1), (x2, y2) in zip(anillo[:-1], anillo[1:]):
                a += (x1 * kx) * (y2 * ky) - (x2 * kx) * (y1 * ky)
            filas.append((round(cx, 7), round(cy, 7), round(abs(a) / 2, 1)))
    print(f"  {f.QuadKey}: {len(filas) - n0} construcciones dentro del dpto")

d = pd.DataFrame(filas, columns=["lon", "lat", "m2"])
print("TOTAL construcciones:", len(d), "| mediana m2:", d.m2.median())
d.to_csv("goya_edificios.csv", index=False)
with zipfile.ZipFile("goya_edificios.zip", "w", zipfile.ZIP_DEFLATED) as z:
    z.write("goya_edificios.csv")
print("LISTO -> goya_edificios.zip", round(os.path.getsize("goya_edificios.zip") / 1e6, 1), "MB")
from google.colab import files; files.download("goya_edificios.zip")
