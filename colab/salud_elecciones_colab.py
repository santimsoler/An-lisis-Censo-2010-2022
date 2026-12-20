# ===== CELDA COLAB 4: centros de salud (REFES) + OSM salud + resultados electorales por mesa (Goya) =====
import io, os, re, time, zipfile, requests, pandas as pd

OUT = "goya_salud_elec"; os.makedirs(OUT, exist_ok=True)
H = {"User-Agent": "Mozilla/5.0 (investigacion censo Goya)"}
BBOX = (-59.70, -30.05, -58.75, -29.00)
LOG = []
def log(m): print(m); LOG.append(str(m))

def bajar(url, intentos=5, **kw):
    for i in range(intentos):
        try:
            r = requests.get(url, headers=H, timeout=900, **kw)
            if r.status_code == 200: return r
            log(f"  {r.status_code} {url[:100]}")
        except Exception as e:
            log(f"  error {type(e).__name__} {url[:100]}")
        time.sleep(10 * (i + 1))
    return None

def ckan(paquete):
    r = bajar("https://datos.gob.ar/api/3/action/package_show", params={"id": paquete})
    if r is None: return []
    rec = r.json()["result"]["resources"]
    for x in rec: log(f"  recurso: {x.get('name')} | {x.get('format')} | {x.get('url')}")
    return rec

def tablas(contenido, nombre):
    """Devuelve (nombre, DataFrame) de csv/xlsx, o de los csv/xlsx dentro de un zip."""
    nombre = nombre.lower()
    if contenido[:2] == b"PK" and not nombre.endswith((".xlsx", ".xls")):
        z = zipfile.ZipFile(io.BytesIO(contenido)); out = []
        for n in z.namelist():
            if n.lower().endswith((".csv", ".txt", ".xlsx", ".zip")):
                out += tablas(z.read(n), n)
        return out
    if nombre.endswith((".xlsx", ".xls")):
        return [(f"{nombre}:{k}", d) for k, d in pd.read_excel(io.BytesIO(contenido), sheet_name=None, dtype=str).items()]
    for sep in [",", ";", "|", "\t"]:
        for enc in ["utf-8", "latin1"]:
            try:
                d = pd.read_csv(io.BytesIO(contenido), sep=sep, dtype=str, encoding=enc, low_memory=False)
                if d.shape[1] > 3: return [(nombre, d)]
            except Exception: pass
    return []

def goya(d):
    txt = d.astype(str).apply(lambda c: c.str.upper())
    ctes = txt.apply(lambda c: c.str.contains("CORRIENTES", na=False)).any(axis=1)
    gy = txt.apply(lambda c: c.str.contains(r"\bGOYA\b", na=False, regex=True)).any(axis=1)
    return d[ctes & gy] if (ctes & gy).any() else d[gy]

# ---------- 1) REFES: establecimientos de salud (publicos y privados, con tipologia)
log("1) REFES")
rec = ckan("salud-listado-establecimientos-salud-asentados-registro-federal-refes")
rec = [x for x in rec if str(x.get("format", "")).lower() in ("csv", "xls", "xlsx", "zip") or x["url"].lower().endswith((".csv", ".xlsx", ".zip"))]
anio = lambda x: max([int(a) for a in re.findall(r"20\d\d", x.get("name", "") + x["url"])] or [0])
for x in sorted(rec, key=anio, reverse=True)[:2]:
    r = bajar(x["url"])
    if r is None: continue
    for nom, d in tablas(r.content, x["url"].split("?")[0]):
        g = goya(d)
        log(f"  {x.get('name')}: {d.shape}, Goya {len(g)}; columnas: {list(d.columns)}")
        if len(g):
            g.to_csv(f"{OUT}/refes_goya_{anio(x)}.csv", index=False)
    if os.path.exists(f"{OUT}/refes_goya_{anio(x)}.csv"): break

# ---------- 2) OpenStreetMap: salud (para coordenadas)
log("2) OSM salud")
S, W, N, E = BBOX[1], BBOX[0], BBOX[3], BBOX[2]
q = f'[out:json][timeout:300];(nwr["amenity"~"hospital|clinic|doctors|health_post"]({S},{W},{N},{E});nwr["healthcare"]({S},{W},{N},{E}););out center tags;'
for url in ["https://overpass.kumi.systems/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
            "https://overpass-api.de/api/interpreter"] * 2:
    try:
        r = requests.post(url, data={"data": q}, headers=H, timeout=400)
        if r.status_code == 200 and r.text.lstrip().startswith("{"):
            open(f"{OUT}/osm_salud.json", "w").write(r.text); log(f"  {len(r.json()['elements'])} elementos"); break
        log(f"  {r.status_code} {url.split('/')[2]}")
    except Exception as e:
        log(f"  {type(e).__name__} {url.split('/')[2]}")
    time.sleep(15)

# ---------- 3) Resultados electorales por mesa (DINE): 2023 generales y 2025 si esta
log("3) Resultados electorales")
for paquete in ["dine-resultados-provisionales-elecciones-2023", "interior-resultados-provisionales-elecciones-2023",
                "dine-resultados-provisionales-elecciones-2025", "dine-resultados-definitivos-elecciones-2023"]:
    rec = ckan(paquete)
    for x in rec:
        nom = (x.get("name", "") + " " + x["url"]).lower()
        if not any(k in nom for k in ["general", "segunda", "2025"]) or "campo" in nom or ".pdf" in nom:
            continue
        r = bajar(x["url"], intentos=3)
        if r is None: continue
        for n2, d in tablas(r.content, x["url"].split("?")[0]):
            cols = [c for c in d.columns if any(k in c.lower() for k in ["distrito", "seccion", "sección"])]
            m = pd.Series(True, index=d.index)
            for c in cols:
                if "distrito" in c.lower() and "nombre" in c.lower(): m &= d[c].str.upper().str.contains("CORRIENTES", na=False)
                if ("seccion" in c.lower() or "sección" in c.lower()) and "nombre" in c.lower(): m &= d[c].str.upper().str.contains("GOYA", na=False)
            g = d[m] if cols else goya(d)
            arch = f"{OUT}/elec_{paquete.split('-')[-1]}_" + re.sub(r"\W+", "_", os.path.basename(n2))[:40] + ".csv"
            g.to_csv(arch, index=False)
            log(f"  {x.get('name')} / {n2}: {d.shape} -> Goya {len(g)}; columnas: {list(d.columns)}")

open(f"{OUT}/log.txt", "w").write("\n".join(LOG))
with zipfile.ZipFile("goya_salud_elec.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for f in os.listdir(OUT): z.write(os.path.join(OUT, f), f)
print("\nLISTO -> goya_salud_elec.zip", round(os.path.getsize("goya_salud_elec.zip") / 1e6, 1), "MB")
from google.colab import files; files.download("goya_salud_elec.zip")
