# ===== CELDA COLAB 5: ordenanzas de barrios (HCD Goya) + barrios en OSM + RENABAP + PNC administrativas (BESS) =====
import io, os, re, json, time, zipfile, requests, pandas as pd
from bs4 import BeautifulSoup

OUT = "goya_barrios"; os.makedirs(OUT, exist_ok=True)
H = {"User-Agent": "Mozilla/5.0 (investigacion censo Goya)"}
S_ = requests.Session(); S_.headers.update(H)
LOG = []
def log(m): print(m); LOG.append(str(m))

def get(url, intentos=3, **kw):
    for i in range(intentos):
        try:
            r = S_.get(url, timeout=120, **kw)
            if r.status_code == 200: return r
            if r.status_code == 404: return None
        except Exception as e:
            pass
        time.sleep(3 * (i + 1))
    return None

# ---------- 1) Ordenanzas del HCD de Goya que mencionan barrios y sus limites
log("1) HCD Goya - ordenanzas")
BASES = ["https://goyahcd.gob.ar", "https://www.goyahcd.gob.ar", "https://www.goyahcd.gov.ar"]
base = next((b for b in BASES if get(b + "/index.php/ordenanzas")), None)
log(f"  sitio: {base}")
links = set()
if base:
    for start in range(0, 6000, 20):                      # paginas del listado
        r = get(f"{base}/index.php/ordenanzas", params={"start": start, "limit": 20})
        if r is None: break
        nuevos = set(re.findall(r'href="(/index\.php/ordenanzas/\d+-[^"]+)"', r.text))
        if not nuevos - links and start > 0: break
        links |= nuevos
        if start % 400 == 0: log(f"  listado start={start}: {len(links)} ordenanzas")
    log(f"  total enlaces: {len(links)}")
CLAVE = re.compile(r"comprendid|delimit|l[ií]mite|al norte|al sur|al este|al oeste|linder|entre las calles", re.I)
encontradas = []
for i, l in enumerate(sorted(links)):
    r = get(base + l)
    if r is None: continue
    soup = BeautifulSoup(r.text, "html.parser")
    art = soup.find("div", itemprop="articleBody") or soup.find("article") or soup
    txt = re.sub(r"\s+", " ", art.get_text(" ")).strip()
    tit = (soup.find("h1") or soup.find("h2") or soup.title).get_text(" ").strip() if (soup.find("h1") or soup.find("h2") or soup.title) else l
    if re.search(r"barrio", txt, re.I) and CLAVE.search(txt):
        encontradas.append({"url": base + l, "titulo": tit, "texto": txt[:20000]})
    if i % 200 == 0: log(f"  revisadas {i}/{len(links)} | con barrios y limites: {len(encontradas)}")
    time.sleep(0.15)
json.dump(encontradas, open(f"{OUT}/ordenanzas_barrios.json", "w"), ensure_ascii=False)
log(f"  ordenanzas con barrios y limites: {len(encontradas)}")

# ---------- 2) OpenStreetMap: barrios (puntos y poligonos) en la ciudad
log("2) OSM barrios")
S, W, N, E = -29.23, -59.34, -29.07, -59.18
q = (f'[out:json][timeout:300];(nwr["place"~"neighbourhood|suburb|quarter"]({S},{W},{N},{E});'
     f'way["landuse"="residential"]["name"]({S},{W},{N},{E});relation["landuse"="residential"]["name"]({S},{W},{N},{E});'
     f'relation["boundary"="administrative"]["admin_level"~"9|10"]({S},{W},{N},{E}););out geom tags;')
for url in ["https://overpass.kumi.systems/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
            "https://overpass-api.de/api/interpreter"] * 2:
    try:
        r = requests.post(url, data={"data": q}, headers=H, timeout=400)
        if r.status_code == 200 and r.text.lstrip().startswith("{"):
            open(f"{OUT}/osm_barrios.json", "w").write(r.text); log(f"  {len(r.json()['elements'])} elementos"); break
        log(f"  {r.status_code} {url.split('/')[2]}")
    except Exception as e:
        log(f"  {type(e).__name__} {url.split('/')[2]}")
    time.sleep(15)

# ---------- 3) RENABAP: barrios populares (poligonos oficiales)
log("3) RENABAP")
r = get("https://datos.gob.ar/api/3/action/package_search", params={"q": "barrios populares RENABAP", "rows": 20})
if r is not None:
    for p in r.json()["result"]["results"]:
        for res in p["resources"]:
            u = res.get("url") or ""
            log(f"  {p['name']} | {res.get('name')} | {res.get('format')} | {u}")
            if res.get("format", "").lower() in ("geojson", "json") or u.lower().endswith((".geojson", ".json")):
                g = get(u)
                if g is not None and g.text.lstrip().startswith("{"):
                    try:
                        fc = g.json()
                        feats = [f for f in fc.get("features", []) if "goya" in json.dumps(f.get("properties", {}), ensure_ascii=False).lower()]
                        if feats:
                            json.dump({"type": "FeatureCollection", "features": feats}, open(f"{OUT}/renabap_goya.geojson", "w"), ensure_ascii=False)
                            log(f"  RENABAP Goya: {len(feats)} barrios")
                    except Exception as e:
                        log(f"  no se pudo leer: {type(e).__name__}")
        if os.path.exists(f"{OUT}/renabap_goya.geojson"): break

# ---------- 4) PNC administrativas por departamento (BESS, ANSES)
log("4) BESS por departamento")
for anio in [2026, 2025, 2024]:
    url = f"https://www.argentina.gob.ar/sites/default/files/boletin_provincias_departamentos_{anio}.xlsx"
    r = get(url)
    if r is None:
        log(f"  {anio}: no disponible"); continue
    open(f"{OUT}/boletin_provincias_departamentos_{anio}.xlsx", "wb").write(r.content)
    hojas = pd.read_excel(io.BytesIO(r.content), sheet_name=None, header=None, dtype=str)
    filas = []
    for k, d in hojas.items():
        m = d.apply(lambda c: c.astype(str).str.upper().str.contains(r"\bGOYA\b", na=False)).any(axis=1)
        for i in d.index[m]:
            filas.append([k] + d.loc[i].tolist())
        # encabezados de la hoja para interpretar las columnas
        filas.append([k, "ENCABEZADOS"] + [" | ".join(d.iloc[:8, j].dropna().astype(str)) for j in range(d.shape[1])])
    pd.DataFrame(filas).to_csv(f"{OUT}/bess_goya_{anio}.csv", index=False)
    log(f"  {anio}: {len(hojas)} hojas, filas de Goya guardadas")

open(f"{OUT}/log.txt", "w").write("\n".join(LOG))
with zipfile.ZipFile("goya_barrios.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for f in os.listdir(OUT): z.write(os.path.join(OUT, f), f)
print("\nLISTO -> goya_barrios.zip", round(os.path.getsize("goya_barrios.zip") / 1e6, 1), "MB")
from google.colab import files; files.download("goya_barrios.zip")
