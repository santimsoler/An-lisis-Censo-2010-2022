# ===== CELDA COLAB 2: padron oficial 2026 (niveles por escuela) + matricula 2024 por escuela =====
import io, os, time, zipfile, requests, pandas as pd

OUT = "goya_escuelas2"; os.makedirs(OUT, exist_ok=True)
H = {"User-Agent": "Mozilla/5.0 (investigacion censo Goya)"}
LOG = []
def log(m): print(m); LOG.append(str(m))

def bajar(url):
    for i in range(4):
        try:
            r = requests.get(url, headers=H, timeout=300, allow_redirects=True)
            if r.status_code == 200 and len(r.content) > 5000:
                return r
            log(f"  {r.status_code} ({len(r.content)} bytes) {url[:80]}")
        except Exception as e:
            log(f"  error {type(e).__name__} {url[:80]}")
        time.sleep(10 * (i + 1))
    return None

def filtrar_ctes(d):
    """Filas de Corrientes: por texto 'CORRIENTES' o por CUE que empieza con 18."""
    txt = d.astype(str).apply(lambda c: c.str.upper())
    m = txt.apply(lambda c: c.str.contains("CORRIENTES", na=False)).any(axis=1)
    for c in d.columns:
        if "cue" in str(c).lower() or "jurisd" in str(c).lower():
            m |= d[c].astype(str).str.strip().str.match(r"^18\d{5,7}$|^18$")
    return d[m]

def leer_excel(contenido, nombre):
    hojas = pd.read_excel(io.BytesIO(contenido), sheet_name=None, header=None, dtype=str)
    out = []
    for k, d in hojas.items():
        for i in range(min(30, len(d))):                      # fila de encabezados
            fila = d.iloc[i].astype(str).str.lower()
            if fila.str.contains("cue|jurisd|provincia").sum() >= 1 and fila.notna().sum() > 4:
                d.columns = [str(x).strip() for x in d.iloc[i]]; d = d.iloc[i + 1:]; break
        out.append((f"{nombre}_{k}", d))
    return out

# ---------- 1) Padron oficial 2026 (y 2025 por si falla)
log("1) Padron oficial")
for url in ["https://www.argentina.gob.ar/sites/default/files/2026.06.16_padron_oficial_establecimientos_educativos_die_icse.xlsx",
            "https://www.argentina.gob.ar/sites/default/files/2025.09.24_padron_oficial_establecimientos_educativos_die_icse_1.xlsx"]:
    r = bajar(url)
    if r is None: continue
    for nom, d in leer_excel(r.content, "padron"):
        ct = filtrar_ctes(d)
        log(f"  {nom}: {d.shape}, Corrientes {len(ct)}; columnas: {list(d.columns)[:40]}")
        if len(ct): ct.to_csv(f"{OUT}/{nom}_corrientes.csv", index=False)
    break

# ---------- 2) Matricula 2024 por escuela (links de SharePoint del Ministerio)
log("2) Matricula 2024")
links = {
    "RA2024_matricula_secciones": "https://ministeriodeeducaciondelanacion-my.sharepoint.com/:x:/g/personal/santiago_pomeranz_educacion_gob_ar/ESkFQBp0i6xAsQxQCXUjNIkBRhMRmywRXGmK_wSLbQcaGQ?e=hMEGTx",
    "RA2024_matricula_por_edad": "https://ministeriodeeducaciondelanacion-my.sharepoint.com/:x:/g/personal/santiago_pomeranz_educacion_gob_ar/EbaV8jDqGGVEmvWVUkAFybYBbDmEbyDSlOXuX74HsU1YyA?e=EgNfvL",
    "RA2024_caracteristicas": "https://ministeriodeeducaciondelanacion-my.sharepoint.com/:x:/g/personal/santiago_pomeranz_educacion_gob_ar/ETYnM6yznjhAsDGJKzosO3kBcbatxfGEaEmZ9Of1NsbyEg?e=4MRMuq",
    "RA_diccionario": "https://ministeriodeeducaciondelanacion-my.sharepoint.com/:x:/g/personal/santiago_pomeranz_educacion_gob_ar/ETNQUApUc51BiLJLGAWuKtkB3PDw1t4QJZCX9d61_6D8-Q?e=hEkxgc",
}
for nom, url in links.items():
    r = bajar(url + "&download=1")
    if r is None:
        log(f"  {nom}: NO SE PUDO"); continue
    cont = r.content
    if cont[:2] == b"PK":                                     # xlsx (o zip)
        try:
            for n2, d in leer_excel(cont, nom):
                ct = d if "diccionario" in nom else filtrar_ctes(d)
                log(f"  {n2}: {d.shape}, Corrientes {len(ct)}; columnas: {list(d.columns)[:25]}")
                ct.to_csv(f"{OUT}/{n2}.csv", index=False)
        except Exception as e:
            open(f"{OUT}/{nom}.bin", "wb").write(cont); log(f"  {nom}: guardado crudo ({type(e).__name__})")
    else:
        try:
            d = pd.read_csv(io.BytesIO(cont), sep=None, engine="python", dtype=str, encoding="latin1")
            ct = filtrar_ctes(d)
            log(f"  {nom}: {d.shape}, Corrientes {len(ct)}; columnas: {list(d.columns)[:25]}")
            ct.to_csv(f"{OUT}/{nom}.csv", index=False)
        except Exception as e:
            log(f"  {nom}: no es tabla (empieza con {cont[:60]!r})")

open(f"{OUT}/log.txt", "w").write("\n".join(LOG))
with zipfile.ZipFile("goya_escuelas2.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for f in os.listdir(OUT): z.write(os.path.join(OUT, f), f)
print("\nLISTO -> goya_escuelas2.zip", round(os.path.getsize("goya_escuelas2.zip") / 1e6, 1), "MB")
from google.colab import files; files.download("goya_escuelas2.zip")
