# ===== CELDA 18 - GOYA ANTES DE 2018: NOTICIAS MUNICIPALES Y DE MEDIOS LOCALES GUARDADAS EN EL ARCHIVO DE INTERNET =====
# Antes de los boletines en PDF, la Municipalidad publicaba en el blog noticias.goya.gov.ar. El Archivo de Internet
# (Wayback Machine, web.archive.org) guarda copias de esas páginas y de medios locales. Esta celda:
#   1. pide al Archivo la lista de páginas guardadas de cada sitio (hasta 2018),
#   2. se queda con las que en la dirección o el título hablan de lluvia, temporal, anegamientos, evacuados, desagües,
#      bombeo, crecida, etc. (en sitios cuya dirección no dice el título, baja todas y filtra por el texto),
#   3. guarda fecha, título, milímetros mencionados y las oraciones donde aparece un barrio junto a anegamiento/agua.
# Sin cuentas. Tarda 20 a 60 minutos (el Archivo es lento). Si se corta, volver a ejecutar: saltea lo ya bajado.
# Al final baja noticias_viejas_goya.zip al celular.
import os, re, time, json, zipfile, hashlib, unicodedata
from concurrent.futures import ThreadPoolExecutor
import requests, pandas as pd
from html.parser import HTMLParser

SITIOS = {   # sitio: (patrón para el Archivo, ¿la dirección dice el título?)
    "municipio_blog": ("noticias.goya.gov.ar/*", True),
    "municipio_web": ("goya.gov.ar/*", True),
    "tngoya": ("tngoya.com/*", False),
}
HASTA = "2018"
MAX_SIN_TITULO = 6000          # tope de páginas a bajar por sitio cuando la dirección no dice el título
H = {"User-Agent": "Mozilla/5.0 (investigacion academica)"}
OUT = "noticias_viejas_goya"; os.makedirs(f"{OUT}/textos", exist_ok=True)
CLAVE = re.compile(r"lluvi|temporal|tormenta|aneg|inund|evacu|desag|pluvial|bombeo|prodego|crecid|creciente|precipit|"
                   r"mil[ií]metro|alcantarill|emergencia", re.I)
OK = re.compile(r"aneg|inund|evacu|desbord|ingres\w* (el )?agua|afectad|asistid|bajo (el )?agua|zona baja|achique|desagot|agua en", re.I)
NO = re.compile(r"estaci[oó]n(es)? de bombeo|reservorio|saneamiento|desmaleza|cronograma|m[oó]dulos? alimentari|licitaci|cloaca", re.I)
MM = re.compile(r"(\d{1,3}(?:[.,]\d)?)\s*(?:mil[ií]metros|mm\b)", re.I)
BARRIOS = ["Los Chacales", "Chacal", "Santa Clara", "Villa Orestina", "Francisco I", "Francisco 1", "Francisco Primero", "Matadero",
           "Ñapinda", "Ñapindá", "Esperanza", "Itatí", "Laguna Bosco", "San Ramón", "Scófano", "Scofano", "Juan XXIII", "Santa Lucía",
           "Arco Iris", "Sarmiento", "Puerto Boca", "La Boca", "Santa Catalina", "Remanso", "Centro", "microcentro", "Santa Rita",
           "Reina de la Paz", "Leandro Alem", "CGT", "Coembotá", "Mariano Moreno", "1° de Mayo", "Villa Vital", "Alberdi",
           "Independencia", "Resurrección", "Ñanderoga", "Aeroclub", "Medalla Milagrosa", "Devoto", "Jardín", "9 de Julio",
           "Bartolomé Mitre", "Costa de las Rosas", "Sargento Cabral", "Yapeyú", "Madre Teresa", "Malvinas", "Belgrano", "Pando"]
def log(m): print(m, flush=True)
def sn(x): return unicodedata.normalize("NFKD", x).encode("ascii", "ignore").decode().lower()
ses = requests.Session(); ses.headers.update(H)


def get(u, t=90):
    for i in range(4):
        try:
            r = ses.get(u, timeout=t)
            if r.status_code == 200: return r
            if r.status_code in (403, 404): return None
        except Exception:
            pass
        time.sleep(5 * (i + 1))
    return None


def cdx(patron):
    f = f"{OUT}/cdx_{hashlib.md5(patron.encode()).hexdigest()[:8]}.json"
    if os.path.exists(f): return json.load(open(f))
    filas, resume = [], None
    while True:
        u = (f"https://web.archive.org/cdx/search/cdx?url={patron}&output=json&fl=timestamp,original,mimetype,statuscode"
             f"&filter=statuscode:200&filter=mimetype:text/html&collapse=urlkey&to={HASTA}&limit=20000&showResumeKey=true")
        if resume: u += f"&resumeKey={resume}"
        r = get(u, 180)
        if r is None: break
        try: d = r.json()
        except Exception: break
        if not d: break
        rows = d[1:]; resume = None
        if rows and len(rows[-1]) == 1: resume = rows[-1][0]; rows = rows[:-1]     # al final: [] y [clave para seguir]
        while rows and rows[-1] == []: rows = rows[:-1]
        filas += [x for x in rows if len(x) == 4]
        log(f"   {patron}: {len(filas)} páginas guardadas")
        if not resume: break
    json.dump(filas, open(f, "w")); return filas


class Texto(HTMLParser):
    def __init__(self):
        super().__init__(); self.p, self.skip, self.t, self.en = [], 0, "", False
    def handle_starttag(self, tag, a):
        if tag in ("script", "style", "nav", "footer", "noscript"): self.skip += 1
        if tag == "title": self.en = True
        if tag in ("p", "br", "div", "li", "h1", "h2", "h3"): self.p.append("\n")
    def handle_endtag(self, tag):
        if tag in ("script", "style", "nav", "footer", "noscript") and self.skip: self.skip -= 1
        if tag == "title": self.en = False
    def handle_data(self, d):
        if self.en: self.t += d
        elif not self.skip: self.p.append(d)


def bajar(item):
    sitio, ts, url = item
    f = f"{OUT}/textos/{sitio}_{hashlib.md5(url.encode()).hexdigest()[:12]}.txt"
    if os.path.exists(f) or os.path.exists(f + ".no"): return None
    r = get(f"https://web.archive.org/web/{ts}id_/{url}")
    if r is None: open(f + ".no", "w").write(""); return None
    p = Texto()
    try: p.feed(r.text)
    except Exception: pass
    txt = re.sub(r"\n\s*\n+", "\n\n", re.sub(r"[ \t]+", " ", "".join(p.p))).strip()
    if not CLAVE.search(p.t + " " + txt[:4000]): open(f + ".no", "w").write(""); return None
    open(f, "w").write(f"# {url}\n# {ts}\n# {p.t.strip()}\n{txt}")
    return f


items = []
for sitio, (patron, con_titulo) in SITIOS.items():
    filas = cdx(patron)
    if con_titulo:
        sel = [(sitio, ts, u) for ts, u, m, s in filas if CLAVE.search(u)]
    else:
        sel = [(sitio, ts, u) for ts, u, m, s in filas if re.search(r"nota|noticia|id_noticia|\d{4,}", u)][:MAX_SIN_TITULO]
    log(f"{sitio}: {len(filas)} páginas en el Archivo; a revisar {len(sel)}")
    items += sel

hechos = 0
with ThreadPoolExecutor(4) as ex:            # el Archivo pide no abusar: pocas conexiones a la vez
    for i, res in enumerate(ex.map(bajar, items)):
        if res: hechos += 1
        if i % 200 == 0: log(f"  {i}/{len(items)} revisadas, {hechos} sobre lluvia o agua")

filas = []
for f in sorted(os.listdir(f"{OUT}/textos")):
    if not f.endswith(".txt"): continue
    lin = open(f"{OUT}/textos/{f}").read().split("\n", 3)
    url, ts, tit, txt = lin[0][2:], lin[1][2:], lin[2][2:], (lin[3] if len(lin) > 3 else "")
    fecha = None
    m = re.search(r"/(19|20)(\d\d)/(\d\d)/", url) or re.search(r"(\d{1,2}) de (enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre) (?:de )?(19|20)(\d\d)", txt[:3000], re.I)
    if m and m.re.pattern.startswith("/("): fecha = f"{m.group(1)}{m.group(2)}-{m.group(3)}"
    elif m:
        meses = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
        fecha = f"{m.group(3)}{m.group(4)}-{meses.index(m.group(2).lower()) + 1:02d}-{int(m.group(1)):02d}"
    t = re.sub(r"\s+", " ", txt); ors = re.split(r"(?<=[.;:!?])\s+", t)
    oraciones, barrios = [], set()
    for i, o in enumerate(ors):
        ctx = (ors[i - 1] if i else "") + " " + o
        if not OK.search(ctx) or NO.search(o): continue
        on = sn(o); bs = [b for b in BARRIOS if re.search(r"\b" + re.escape(sn(b)) + r"\b", on)]
        if bs: barrios |= set(bs); oraciones.append(o[:400])
    filas.append({"sitio": f.split("_")[0], "fecha": fecha or ts[:4] + "-" + ts[4:6] + "-" + ts[6:8] + " (copia)", "titulo": tit,
                  "url": url, "mm": ";".join(sorted({x.replace(",", ".") for x in MM.findall(t)}, key=float)),
                  "barrios": ";".join(sorted(barrios)), "oraciones_barrio_agua": " || ".join(oraciones)[:5000]})
N = pd.DataFrame(filas).sort_values("fecha") if filas else pd.DataFrame()
N.to_csv(f"{OUT}/noticias.csv", index=False)
log(f"\n{len(N)} noticias sobre lluvia o agua")
if len(N): log(N.groupby([N.sitio, N.fecha.str[:4]]).size().to_string())
zf = f"{OUT}.zip"
with zipfile.ZipFile(zf, "w", zipfile.ZIP_DEFLATED) as z:
    for raiz, _, archivos in os.walk(OUT):
        for a in archivos:
            if not a.endswith(".no"): z.write(os.path.join(raiz, a))
log(f"LISTO -> {zf} {os.path.getsize(zf)/1e6:.1f} MB")
try:
    from google.colab import files; files.download(zf)
except Exception:
    pass
