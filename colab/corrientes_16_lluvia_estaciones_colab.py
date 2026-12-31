# ===== CELDA 16 - LLUVIA DIARIA MEDIDA EN ESTACIONES (SMN Y OTRAS) CERCA DE GOYA Y DE CORRIENTES =====
# El SMN no publica en datos abiertos la lluvia diaria histórica, pero sus estaciones se transmiten por la red mundial y
# NOAA las guarda en GHCN-Daily (sin cuenta). Esta celda busca las estaciones argentinas, paraguayas y brasileñas
# a menos de 150 km de Goya o de Corrientes y baja su lluvia diaria completa (desde que existe cada una).
# Al final baja lluvia_estaciones.zip al celular. Tarda unos minutos.
import os, io, gzip, math, zipfile, requests, pandas as pd
H = {"User-Agent": "Mozilla/5.0 (investigacion academica)"}
BASE = "https://www.ncei.noaa.gov/pub/data/ghcn/daily/"
CIUDADES = {"Goya": (-29.14, -59.26), "Corrientes": (-27.47, -58.83)}
RADIO_KM = 150
OUT = "lluvia_estaciones"; os.makedirs(OUT, exist_ok=True)
def log(m): print(m, flush=True)
def km(a, b, c, d):
    p = math.pi / 180
    return 6371 * 2 * math.asin(math.sqrt(math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2))

txt = requests.get(BASE + "ghcnd-stations.txt", headers=H, timeout=300).text
est = []
for l in txt.splitlines():
    i, la, lo, nom = l[0:11], float(l[12:20]), float(l[21:30]), l[41:71].strip()
    if i[:2] not in ("AR", "PA", "BR"): continue
    d = {c: km(la, lo, *xy) for c, xy in CIUDADES.items()}
    if min(d.values()) <= RADIO_KM:
        est.append({"id": i, "nombre": nom, "lat": la, "lon": lo, **{f"km_{c}": round(v) for c, v in d.items()}})
E = pd.DataFrame(est); log(f"{len(E)} estaciones a menos de {RADIO_KM} km:\n{E.to_string(index=False)}")
filas = []
for e in E.itertuples():
    try:
        r = requests.get(f"{BASE}by_station/{e.id}.csv.gz", headers=H, timeout=300)
        if r.status_code != 200: log(f"  {e.id} {e.nombre}: no está ({r.status_code})"); continue
        d = pd.read_csv(io.BytesIO(gzip.decompress(r.content)), header=None, usecols=[0, 1, 2, 3, 5],
                        names=["id", "fecha", "var", "valor", "calidad"], dtype={"fecha": str, "calidad": str})
        p = d[(d["var"] == "PRCP") & d.calidad.isna()].copy()
        if p.empty: log(f"  {e.id} {e.nombre}: sin lluvia"); continue
        p["mm"] = p.valor / 10; p["fecha"] = pd.to_datetime(p.fecha)
        p[["id", "fecha", "mm"]].to_csv(f"{OUT}/{e.id}.csv", index=False)
        filas.append({"id": e.id, "nombre": e.nombre, "desde": p.fecha.min().date(), "hasta": p.fecha.max().date(), "dias": len(p),
                      "max_diaria_mm": p.mm.max(), "fecha_max": p.loc[p.mm.idxmax(), "fecha"].date()})
        log(f"  {e.id} {e.nombre}: {len(p)} días, {p.fecha.min().date()} a {p.fecha.max().date()}, máx {p.mm.max()} mm")
    except Exception as ex:
        log(f"  {e.id}: error {type(ex).__name__}")
E.merge(pd.DataFrame(filas), on=["id", "nombre"], how="left").to_csv(f"{OUT}/estaciones.csv", index=False)
zf = f"{OUT}.zip"
with zipfile.ZipFile(zf, "w", zipfile.ZIP_DEFLATED) as z:
    for f in os.listdir(OUT): z.write(f"{OUT}/{f}")
log(f"LISTO -> {zf} {os.path.getsize(zf)/1e6:.1f} MB")
try:
    from google.colab import files; files.download(zf)
except Exception:
    pass
