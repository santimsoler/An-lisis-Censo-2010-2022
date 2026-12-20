# ===== CELDA COLAB 4b: REFES (salud) + resultados electorales 2023 por mesa en Goya — corregida =====
import io, os, re, time, zipfile, requests, urllib3, pandas as pd
urllib3.disable_warnings()

OUT = "goya_salud_elec"; os.makedirs(OUT, exist_ok=True)
H = {"User-Agent": "Mozilla/5.0 (investigacion censo Goya)"}
LOG = []
def log(m): print(m); LOG.append(str(m))

def bajar(url, intentos=3):
    for u in [url, url.replace("http://", "https://")]:
        for i in range(intentos):
            try:
                # datos.salud.gob.ar tiene el certificado vencido: se baja sin verificarlo (son datos publicos)
                r = requests.get(u, headers=H, timeout=900, verify=("salud.gob.ar" not in u))
                if r.status_code == 200 and len(r.content) > 1000: return r
                log(f"  {r.status_code} {u[:100]}")
            except Exception as e:
                log(f"  error {type(e).__name__} {u[:100]}")
            time.sleep(5 * (i + 1))
    return None

# ---------- 1) REFES 2024 (si falla, 2022 y 2021)
log("1) REFES")
REFES = ["http://datos.salud.gob.ar/dataset/336cf4d9-447a-44c4-8e34-0ba1fc293d55/resource/5d5710df-cf3f-4d91-b9c5-aecab1e06018/download/establecimientos-asistenciales-asentados-registro-federal-refes-20241227.xlsx",
         "http://datos.salud.gob.ar/dataset/336cf4d9-447a-44c4-8e34-0ba1fc293d55/resource/5421da9d-007b-46e6-8a24-02e08ce5c8b0/download/establecimientos-asistenciales-asentados-registro-federal-refes-20220404.xlsx",
         "http://datos.salud.gob.ar/dataset/336cf4d9-447a-44c4-8e34-0ba1fc293d55/resource/cccd5cbd-af97-484f-82e5-7d40e3b358d5/download/establecimientos-asistenciales-asentados-registro-federal-refes-enero-2021.csv"]
for url in REFES:
    r = bajar(url)
    if r is None: continue
    if url.endswith(".xlsx"):
        hojas = pd.read_excel(io.BytesIO(r.content), sheet_name=None, dtype=str)
        d = max(hojas.values(), key=len)
    else:
        d = pd.read_csv(io.BytesIO(r.content), dtype=str, encoding="latin1", sep=None, engine="python")
    txt = d.astype(str).apply(lambda c: c.str.upper())
    m = txt.apply(lambda c: c.str.contains(r"\bGOYA\b", na=False)).any(axis=1) & txt.apply(lambda c: c.str.contains("CORRIENTES", na=False)).any(axis=1)
    d[m].to_csv(f"{OUT}/refes_goya.csv", index=False)
    log(f"  {url.split('/')[-1]}: {d.shape}, Goya {int(m.sum())}; columnas: {list(d.columns)}")
    break

# ---------- 2) OSM salud
log("2) OSM salud")
q = '[out:json][timeout:300];(nwr["amenity"~"hospital|clinic|doctors|health_post"](-30.05,-59.70,-29.00,-58.75);nwr["healthcare"](-30.05,-59.70,-29.00,-58.75););out center tags;'
for url in ["https://overpass.kumi.systems/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter"] * 2:
    try:
        r = requests.post(url, data={"data": q}, headers=H, timeout=400)
        if r.status_code == 200 and r.text.lstrip().startswith("{"):
            open(f"{OUT}/osm_salud.json", "w").write(r.text); log(f"  {len(r.json()['elements'])} elementos"); break
    except Exception as e:
        log(f"  {type(e).__name__}")
    time.sleep(15)

# ---------- 3) Resultados 2023 por mesa (generales, segunda vuelta y PASO): solo la seccion Goya de Corrientes
log("3) Resultados electorales 2023")
ZIPS = {"generales": "https://www.argentina.gob.ar/sites/default/files/2023_generales_1.zip",
        "segundavuelta": "https://www.argentina.gob.ar/sites/default/files/2023_segundavuelta.zip",
        "paso": "https://www.argentina.gob.ar/sites/default/files/dine-resultados/2023-PROVISORIOS_PASO.zip"}
for nom, url in ZIPS.items():
    r = bajar(url)
    if r is None: continue
    z = zipfile.ZipFile(io.BytesIO(r.content))
    for n in z.namelist():
        if not n.lower().endswith(".csv"): continue
        if "resultado" in n.lower():
            partes = []
            for ch in pd.read_csv(z.open(n), dtype=str, chunksize=1_000_000):
                m = ch.distrito_nombre.str.upper().str.contains("CORRIENTES", na=False) & ch.seccion_nombre.str.upper().str.contains("GOYA", na=False)
                partes.append(ch[m])
            g = pd.concat(partes)
            g.to_csv(f"{OUT}/elec2023_{nom}_goya.csv", index=False)
            log(f"  {nom}: {len(g)} filas de Goya | mesas {g.mesa_id.nunique()} | circuitos {sorted(g.circuito_id.unique())[:30]}")
        elif "ambito" in n.lower():
            d = pd.read_csv(z.open(n), dtype=str)
            d[d.distrito_nombre.str.upper().str.contains("CORRIENTES", na=False)].to_csv(f"{OUT}/ambitos_{nom}_corrientes.csv", index=False)

open(f"{OUT}/log.txt", "w").write("\n".join(LOG))
with zipfile.ZipFile("goya_salud_elec.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for f in os.listdir(OUT): z.write(os.path.join(OUT, f), f)
print("\nLISTO -> goya_salud_elec.zip", round(os.path.getsize("goya_salud_elec.zip") / 1e6, 2), "MB")
from google.colab import files
try:
    files.download("goya_salud_elec.zip")
except Exception as e:
    print("No se pudo bajar automaticamente:", e)
print("Si no se descarga: menu de la izquierda (icono de carpeta) -> goya_salud_elec.zip -> tres puntitos -> Descargar")
