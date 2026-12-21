# ===== CELDA 7 - CORRIENTES: DATOS ECONOMICOS =====
# Pegar en UNA celda de Colab y ejecutar. Tarda 15 a 40 minutos. Si se corta, volver a ejecutar: saltea lo que ya bajo.
# Al final baja corrientes_economia.zip. Baja:
#  1) CEP XXI: establecimientos productivos formales con coordenadas (Corrientes) y empleo por departamento y actividad.
#  2) CEP XXI: puestos de trabajo y salarios de los asalariados registrados por departamento (series), lo que haya.
#  3) BCRA: depositos y prestamos por localidad (series trimestrales), los anos 2010, 2022 y el ultimo.
#  4) Overture Maps: comercios y servicios (places) de la provincia.
#  5) INDEC: Censo Nacional Agropecuario 2018 por departamento (cuadros), si estan publicados en planilla.
import subprocess, sys, os, io, re, time, json, zipfile, requests, urllib3
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "overturemaps", "geopandas", "pyarrow", "openpyxl", "xlrd"], check=False)
import pandas as pd
urllib3.disable_warnings()

OUT = "corrientes_economia"; os.makedirs(OUT, exist_ok=True)
H = {"User-Agent": "Mozilla/5.0 (investigacion censo Corrientes)"}
W, S, E, N = -59.90, -30.80, -55.55, -27.20          # provincia de Corrientes con margen
PROV = 18
def log(m): print(m, flush=True)
def bajar(url, intentos=3, **kw):
    for i in range(intentos):
        try:
            r = requests.get(url, headers=H, timeout=900, verify=False, **kw)
            if r.status_code == 200 and len(r.content) > 500: return r
            log(f"  {r.status_code} {url[:110]}")
        except Exception as e:
            log(f"  error {type(e).__name__} {url[:110]}")
        time.sleep(5 * (i + 1))
    return None

# ---------- 1) CEP XXI: establecimientos productivos
log("1) CEP XXI establecimientos")
CEP = "https://cdn.produccion.gob.ar/cdn-cep/establecimientos-productivos/"
for nom in ["distribucion_establecimientos_productivos_sexo.csv", "actividades_establecimientos.csv",
            "Datos_por_departamento_y_actividad.csv", "codigo_departamento_provincia.csv",
            "Metodologia_establecimiento_productivos.pdf"]:
    f = f"{OUT}/cep_{nom}"
    if os.path.exists(f): continue
    r = bajar(CEP + nom)
    if r is None: continue
    if nom.startswith("distribucion"):          # el archivo nacional es grande: se guarda solo Corrientes
        d = pd.read_csv(io.BytesIO(r.content), low_memory=False)
        col = next((c for c in d.columns if "provincia" in c.lower() and "id" in c.lower()), None) or \
              next((c for c in d.columns if "provincia" in c.lower()), None)
        if col is not None and pd.api.types.is_numeric_dtype(d[col]):
            d = d[d[col] == PROV]
        elif col is not None:
            d = d[d[col].astype(str).str.upper().str.contains("CORRIENTES")]
        else:
            lat = next(c for c in d.columns if c.lower().startswith("lat")); lon = next(c for c in d.columns if c.lower().startswith("lon"))
            d = d[d[lat].between(S, N) & d[lon].between(W, E)]
        d.to_csv(f, index=False); log(f"  {nom}: {len(d)} establecimientos de Corrientes; columnas: {list(d.columns)}")
    elif nom.startswith("Datos_por_departamento"):
        d = pd.read_csv(io.BytesIO(r.content), low_memory=False)
        col = next((c for c in d.columns if "depto" in c.lower() or "departamento" in c.lower()), None)
        if col is not None:
            d = d[d[col].astype(str).str.zfill(5).str.startswith(f"{PROV:02d}")]
        d.to_csv(f, index=False); log(f"  {nom}: {len(d)} filas; columnas: {list(d.columns)}")
    else:
        open(f, "wb").write(r.content); log(f"  {nom}")

# ---------- 2) CEP XXI: puestos y salarios por departamento (busqueda en el catalogo de datos.gob.ar)
log("2) CEP XXI puestos y salarios por departamento")
if not os.path.exists(f"{OUT}/cep_series_departamento_lista.json"):
    vistos = []
    for q in ["puestos de trabajo departamento asalariados registrados", "salario departamento asalariados registrados",
              "empresas empleadoras departamento"]:
        try:
            r = requests.get("https://datos.gob.ar/api/3/action/package_search", params={"q": q, "rows": 30}, headers=H, timeout=120)
            for p in r.json()["result"]["results"]:
                if "CEP" not in json.dumps(p.get("organization", {}), ensure_ascii=False) and "produccion" not in p.get("name", ""):
                    continue
                for res in p.get("resources", []):
                    nombre = (res.get("name") or "") + " " + (res.get("description") or "")
                    u = res.get("url", "")
                    if not u.lower().endswith(".csv") or u in [v["url"] for v in vistos]: continue
                    if re.search(r"depart|depto|partido", nombre, re.I):
                        vistos.append({"dataset": p.get("title"), "recurso": res.get("name"), "url": u})
        except Exception as e:
            log(f"  catalogo fallo: {type(e).__name__}")
    json.dump(vistos, open(f"{OUT}/cep_series_departamento_lista.json", "w"), ensure_ascii=False, indent=1)
    log(f"  {len(vistos)} series por departamento encontradas")
for i, v in enumerate(json.load(open(f"{OUT}/cep_series_departamento_lista.json"))):
    f = f"{OUT}/cep_depto_{i:02d}_{re.sub(r'[^a-z0-9]+', '_', (v['recurso'] or '').lower())[:60]}.csv"
    if os.path.exists(f): continue
    r = bajar(v["url"])
    if r is None: continue
    try:
        d = pd.read_csv(io.BytesIO(r.content), low_memory=False)
        col = next((c for c in d.columns if re.search(r"depart|depto|partido", c, re.I) and re.search(r"id|cod", c, re.I)), None)
        if col is not None:
            d = d[d[col].astype(str).str.replace(".0", "", regex=False).str.zfill(5).str.startswith(f"{PROV:02d}")]
        else:
            pc = next((c for c in d.columns if "prov" in c.lower()), None)
            if pc is not None:
                d = d[d[pc].astype(str).str.upper().str.contains("CORRIENTES|^18$", regex=True)]
        d.to_csv(f, index=False); log(f"  {v['recurso']}: {len(d)} filas de Corrientes")
    except Exception as e:
        log(f"  {v['recurso']}: no se pudo leer ({type(e).__name__})")

# ---------- 3) BCRA: depositos y prestamos por localidad
log("3) BCRA por localidad")
PAG = "https://www.bcra.gob.ar/depositos-y-otros-pasivos-de-las-entidades-financieras/"
if not os.path.exists(f"{OUT}/bcra_links.json"):
    links = []
    r = bajar(PAG)
    if r is not None:
        for u in re.findall(r'(?:href|value|data-url)="([^"]+)"', r.text):
            if re.search(r"loc", u, re.I) and re.search(r"\.(xls|xlsx|xlsm|zip|txt)$", u, re.I):
                links.append(u if u.startswith("http") else "https://www.bcra.gob.ar" + ("" if u.startswith("/") else "/") + u)
    json.dump(sorted(set(links)), open(f"{OUT}/bcra_links.json", "w"), indent=1)
    log(f"  {len(set(links))} archivos por localidad en la pagina")
links = json.load(open(f"{OUT}/bcra_links.json"))
anios = sorted({int(a) for u in links for a in re.findall(r"(19\d\d|20\d\d)", u)})
quiero = {2010, 2022, max(anios)} if anios else set()
for u in links:
    a = re.findall(r"(19\d\d|20\d\d)", u)
    if a and int(a[-1]) not in quiero: continue
    f = f"{OUT}/bcra_" + u.split("/")[-1]
    if os.path.exists(f): continue
    r = bajar(u)
    if r is not None: open(f, "wb").write(r.content); log(f"  {u.split('/')[-1]}")
if not links:
    log("  No se encontraron los archivos por localidad en la pagina del BCRA: anotar el link del boton 'Descargar' de 'Por localidad' y pasarmelo.")

# ---------- 4) Overture: comercios y servicios
log("4) Overture places")
if not os.path.exists(f"{OUT}/places_corrientes.csv.gz"):
    try:
        subprocess.run(["overturemaps", "download", f"--bbox={W},{S},{E},{N}", "-f", "geoparquet", "--type=place",
                        "-o", "ctes_places.parquet"], check=True, timeout=5400)
        import geopandas as gpd
        g = gpd.read_parquet("ctes_places.parquet")
        cat = g["categories"].apply(lambda c: (c or {}).get("primary") if isinstance(c, dict) else None) if "categories" in g else None
        nom = g["names"].apply(lambda n: (n or {}).get("primary") if isinstance(n, dict) else None) if "names" in g else None
        d = pd.DataFrame({"nombre": nom, "categoria": cat, "confianza": g.get("confidence"),
                          "lon": g.geometry.x.round(6), "lat": g.geometry.y.round(6)})
        d.to_csv(f"{OUT}/places_corrientes.csv.gz", index=False, compression="gzip"); log(f"  {len(d)} lugares")
    except Exception as e:
        log(f"  Overture places fallo: {type(e).__name__} {str(e)[:150]}")

# ---------- 5) INDEC: CNA 2018 por departamento
log("5) CNA 2018")
if not os.path.exists(f"{OUT}/cna2018_links.json"):
    links = []
    for pag in ["https://www.indec.gob.ar/indec/web/Nivel4-Tema-3-8-87", "https://www.indec.gob.ar/indec/web/Nivel3-Tema-3-8"]:
        r = bajar(pag)
        if r is None: continue
        for u in re.findall(r'href="([^"]+\.(?:xls|xlsx|zip))"', r.text, re.I):
            if re.search(r"cna", u, re.I):
                links.append(u if u.startswith("http") else "https://www.indec.gob.ar" + ("" if u.startswith("/") else "/") + u)
    json.dump(sorted(set(links)), open(f"{OUT}/cna2018_links.json", "w"), indent=1)
    log(f"  {len(set(links))} planillas del CNA")
for u in json.load(open(f"{OUT}/cna2018_links.json")):
    f = f"{OUT}/cna2018_" + u.split("/")[-1]
    if os.path.exists(f): continue
    r = bajar(u)
    if r is not None: open(f, "wb").write(r.content); log(f"  {u.split('/')[-1]}")

# ---------- zip
zf = "corrientes_economia.zip"
with zipfile.ZipFile(zf, "w", zipfile.ZIP_DEFLATED) as z:
    for a in os.listdir(OUT): z.write(os.path.join(OUT, a))
log(f"\nLISTO -> {zf} {os.path.getsize(zf) / 1e6:.1f} MB")
for a in sorted(os.listdir(OUT)): log(f"  {a}  {os.path.getsize(os.path.join(OUT, a)) / 1e6:.2f} MB")
try:
    from google.colab import files; files.download(zf)
except Exception:
    pass
print("Si no se descarga: icono de carpeta a la izquierda -> corrientes_economia.zip -> tres puntitos -> Descargar")
