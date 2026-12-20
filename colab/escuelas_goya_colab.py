# ===== CELDA COLAB: escuelas de Goya (ubicacion, niveles, matricula) + red de calles y caminos =====
# Baja todo a la carpeta goya_escuelas/ y arma goya_escuelas.zip para subir al chat.
import os, io, json, time, zipfile, requests, pandas as pd

OUT = "goya_escuelas"; os.makedirs(OUT, exist_ok=True)
H = {"User-Agent": "Mozilla/5.0 (investigacion censo Goya)"}
BBOX = (-60.05, -29.95, -58.55, -28.75)          # lon_min, lat_min, lon_max, lat_max (dpto Goya con margen)
LOG = []
def log(m): print(m); LOG.append(str(m))

def bajar(url, **kw):
    for i in range(3):
        try:
            r = requests.get(url, headers=H, timeout=180, **kw)
            if r.status_code == 200: return r
            log(f"  {r.status_code} {url[:90]}")
        except Exception as e:
            log(f"  error {type(e).__name__} {url[:90]}")
        time.sleep(5 * (i + 1))
    return None

def es_goya(df):
    """Filas de Corrientes / Goya, sin depender de como se llamen las columnas."""
    txt = df.astype(str).apply(lambda c: c.str.upper())
    ctes = txt.apply(lambda c: c.str.contains("CORRIENTES", na=False)).any(axis=1)
    cue = [c for c in df.columns if "cue" in c.lower()]
    if cue: ctes |= df[cue[0]].astype(str).str.startswith("18")
    goya = txt.apply(lambda c: c.str.fullmatch(r"\s*GOYA\s*", na=False)).any(axis=1)
    return df[ctes], df[ctes & goya]

def leer_tabla(contenido, nombre):
    nombre = nombre.lower()
    if nombre.endswith(".zip"):
        z = zipfile.ZipFile(io.BytesIO(contenido)); out = []
        for n in z.namelist():
            if n.lower().endswith((".csv", ".xlsx", ".xls", ".txt")):
                out += leer_tabla(z.read(n), n)
        return out
    if nombre.endswith((".xlsx", ".xls")):
        hojas = pd.read_excel(io.BytesIO(contenido), sheet_name=None, dtype=str)
        res = []
        for k, d in hojas.items():               # el padron trae filas de titulo: buscar la fila de encabezados
            for i in range(min(15, len(d))):
                fila = d.iloc[i].astype(str).str.lower()
                if fila.str.contains("cue").any():
                    d.columns = d.iloc[i]; d = d.iloc[i + 1:]; break
            res.append((f"{nombre}:{k}", d))
        return res
    for sep in [";", ",", "|", "\t"]:
        for enc in ["utf-8", "latin1"]:
            try:
                d = pd.read_csv(io.BytesIO(contenido), sep=sep, dtype=str, encoding=enc, low_memory=False)
                if d.shape[1] > 3: return [(nombre, d)]
            except Exception: pass
    return []

def ckan(paquete, filtro_nombre):
    r = bajar("https://datos.gob.ar/api/3/action/package_show", params={"id": paquete})
    if r is None: return []
    recursos = r.json()["result"]["resources"]
    for x in recursos: log(f"  recurso: {x.get('name')} -> {x.get('url')}")
    return [x for x in recursos if filtro_nombre(x.get("name", ""))]

# ---------- 1) Padron oficial de establecimientos (ultimo)
log("1) Padron oficial de establecimientos")
rec = ckan("educacion-padron-oficial-establecimientos-educativos", lambda n: "2026" in n or "junio" in n.lower())
for x in rec[:1]:
    r = bajar(x["url"])
    if r is not None:
        for nom, d in leer_tabla(r.content, x["url"].split("?")[0]):
            ct, go = es_goya(d)
            log(f"  {nom}: {len(d)} filas, Corrientes {len(ct)}, Goya {len(go)}")
            ct.to_csv(f"{OUT}/padron_corrientes.csv", index=False)

# ---------- 2) API Georef: establecimientos educativos con coordenadas
log("2) Georef establecimientos educativos")
r = bajar("https://apis.datos.gob.ar/georef/api/v2.0/establecimientos-educativos",
          params={"provincia": "Corrientes", "departamento": "Goya", "max": 5000})
if r is None:
    r = bajar("https://apis.datos.gob.ar/georef/api/establecimientos-educativos",
              params={"provincia": "Corrientes", "departamento": "Goya", "max": 5000})
if r is not None:
    open(f"{OUT}/georef_establecimientos_goya.json", "w").write(r.text)
    try: log(f"  {len(r.json().get('establecimientos', r.json().get('establecimientos_educativos', [])))} establecimientos")
    except Exception: log("  guardado")

# ---------- 3) Mapa Educativo Nacional (WFS)
log("3) Mapa Educativo WFS")
for base in ["https://mapa.educacion.gob.ar/geoserver/ows", "https://mapa.educacion.gob.ar/geoserver/wfs",
             "http://mapa.educacion.gob.ar/geoserver/ows"]:
    r = bajar(base, params={"service": "WFS", "request": "GetCapabilities"})
    if r is None: continue
    import re
    capas = sorted(set(re.findall(r"<(?:wfs:)?Name>([^<]+)</(?:wfs:)?Name>", r.text)))
    log(f"  {len(capas)} capas; con 'establec': {[c for c in capas if 'establec' in c.lower()]}")
    open(f"{OUT}/wfs_capas.txt", "w").write("\n".join(capas))
    for capa in [c for c in capas if "establec" in c.lower()]:
        g = bajar(base, params={"service": "WFS", "version": "1.0.0", "request": "GetFeature", "typeName": capa,
                                "outputFormat": "application/json", "bbox": ",".join(map(str, BBOX)) + ",EPSG:4326"})
        if g is not None and g.text.lstrip().startswith("{"):
            n = len(g.json().get("features", []))
            log(f"  {capa}: {n} establecimientos")
            open(f"{OUT}/wfs_{capa.replace(':', '_')}.geojson", "w").write(g.text)
    break

# ---------- 4) Matricula por escuela (Relevamiento Anual, base por escuela)
log("4) Matricula por escuela")
for anio in [2025, 2024, 2023]:
    rec = ckan(f"educacion-base-datos-por-escuela-{anio}", lambda n: "matr" in n.lower() or "caracter" in n.lower())
    if not rec: continue
    for x in rec:
        r = bajar(x["url"])
        if r is None: continue
        for nom, d in leer_tabla(r.content, x["url"].split("?")[0]):
            ct, go = es_goya(d)
            arch = f"{OUT}/RA{anio}_" + "".join(ch if ch.isalnum() else "_" for ch in x["name"])[:50] + ".csv"
            ct.to_csv(arch, index=False)
            log(f"  {x['name']}: {len(d)} filas, Corrientes {len(ct)}; columnas: {list(d.columns)[:12]}")
    break

# ---------- 5) OpenStreetMap: escuelas y red completa de calles y caminos
log("5) OpenStreetMap")
S, W, N, E = BBOX[1], BBOX[0], BBOX[3], BBOX[2]
consultas = {
    "osm_escuelas": f'[out:json][timeout:300];(nwr["amenity"~"school|kindergarten|college|university"]({S},{W},{N},{E}););out center tags;',
    "osm_red_vial": f'[out:json][timeout:600];way["highway"]["highway"!~"footway|steps|cycleway|bridleway|construction|proposed|platform|corridor|elevator"]({S},{W},{N},{E});out geom tags;',
}
espejos = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter",
           "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]
for nom, q in consultas.items():
    ok = False
    for url in espejos * 2:
        try:
            r = requests.post(url, data={"data": q}, headers=H, timeout=700)
            if r.status_code == 200 and r.text.lstrip().startswith("{"):
                open(f"{OUT}/{nom}.json", "w").write(r.text)
                log(f"  {nom}: {len(r.json()['elements'])} elementos ({url.split('/')[2]})"); ok = True; break
            log(f"  {nom}: {r.status_code} en {url.split('/')[2]}")
        except Exception as e:
            log(f"  {nom}: {type(e).__name__} en {url.split('/')[2]}")
        time.sleep(20)
    if not ok: log(f"  {nom}: NO SE PUDO")

# ---------- zip para subir
open(f"{OUT}/log.txt", "w").write("\n".join(LOG))
with zipfile.ZipFile("goya_escuelas.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for f in os.listdir(OUT): z.write(os.path.join(OUT, f), f)
print("\nLISTO -> goya_escuelas.zip", round(os.path.getsize("goya_escuelas.zip") / 1e6, 1), "MB")
from google.colab import files; files.download("goya_escuelas.zip")
