# ===== CELDA COLAB 3b: construcciones del lado de Goya (Overture Maps; respaldo Google Open Buildings) =====
# Microsoft no tiene cobertura del lado correntino: lo que bajo era Reconquista y Avellaneda (Santa Fe).
# Overture junta OpenStreetMap + Microsoft + Google Open Buildings + Esri.
import subprocess, sys, os, io, gzip, math, zipfile, requests
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "overturemaps", "geopandas", "pyarrow", "s2sphere"], check=False)
import pandas as pd, geopandas as gpd

W, S, E, N = -59.70, -30.05, -58.75, -29.00        # dpto Goya (lado correntino)
CHEQUEO = {"Goya": (-59.267, -29.141), "Carolina": (-59.18, -29.15), "Reconquista (no deberia entrar)": (-59.65, -29.15)}

def chequear(d, etiqueta):
    print(etiqueta, "total:", len(d))
    for n, (x, y) in CHEQUEO.items():
        m = (abs(d.lon - x) < 0.03) & (abs(d.lat - y) < 0.03)
        print(f"   cerca de {n}: {int(m.sum())}")

d = None
# ---------- 1) Overture Maps
try:
    subprocess.run(["overturemaps", "download", f"--bbox={W},{S},{E},{N}", "-f", "geoparquet",
                    "--type=building", "-o", "goya_overture.parquet"], check=True, timeout=3600)
    g = gpd.read_parquet("goya_overture.parquet")
    g = g.set_crs(4326, allow_override=True)
    gm = g.to_crs(22185)
    c = gm.geometry.centroid.to_crs(4326)
    fuente = g["sources"].astype(str).str.extract(r"'dataset': '([^']+)'")[0] if "sources" in g else "overture"
    d = pd.DataFrame({"lon": c.x.round(7), "lat": c.y.round(7), "m2": gm.geometry.area.round(1), "fuente": fuente})
    chequear(d, "Overture")
    print(d.fuente.value_counts().head())
except Exception as e:
    print("Overture fallo:", type(e).__name__, e)

# ---------- 2) Respaldo: Google Open Buildings v3 (puntos), si Overture no trajo Goya
cerca_goya = 0 if d is None else int(((abs(d.lon + 59.267) < 0.03) & (abs(d.lat + 29.141) < 0.03)).sum())
if cerca_goya < 1000:
    import s2sphere
    cel = s2sphere.CellId.from_lat_lng(s2sphere.LatLng.from_degrees(-29.4, -59.2)).parent(4)
    tok = cel.to_token()
    print("Google Open Buildings, celda S2:", tok)
    filas = []
    for url in [f"https://storage.googleapis.com/open-buildings-data/v3/points_s2_level_4_gzip/{tok}_buildings.csv.gz",
                f"https://storage.googleapis.com/open-buildings-data/v3/polygons_s2_level_4_gzip/{tok}_buildings.csv.gz"]:
        try:
            r = requests.get(url, stream=True, timeout=3600)
            if r.status_code != 200:
                print("  ", r.status_code, url); continue
            for ch in pd.read_csv(gzip.GzipFile(fileobj=r.raw), usecols=["latitude", "longitude", "area_in_meters", "confidence"],
                                  chunksize=2_000_000):
                m = ch.longitude.between(W, E) & ch.latitude.between(S, N) & (ch.confidence >= 0.70)
                filas.append(ch[m])
            break
        except Exception as e:
            print("  error", type(e).__name__, url)
    if filas:
        gg = pd.concat(filas)
        d = pd.DataFrame({"lon": gg.longitude.round(7), "lat": gg.latitude.round(7), "m2": gg.area_in_meters.round(1), "fuente": "google"})
        chequear(d, "Google Open Buildings")

if d is not None and len(d):
    d.to_csv("goya_edificios2.csv", index=False)
    with zipfile.ZipFile("goya_edificios2.zip", "w", zipfile.ZIP_DEFLATED) as z:
        z.write("goya_edificios2.csv")
    print("LISTO -> goya_edificios2.zip", round(os.path.getsize("goya_edificios2.zip") / 1e6, 1), "MB")
    from google.colab import files; files.download("goya_edificios2.zip")
else:
    print("No se consiguieron construcciones")
