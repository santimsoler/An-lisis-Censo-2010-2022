# ===== CELDA 17 - CORRIENTES CAPITAL: NOTICIAS OFICIALES SOBRE LLUVIAS Y ANEGAMIENTOS (MUNICIPIO Y PROVINCIA) =====
# La Municipalidad de Corrientes no publica boletines diarios en PDF como Goya: publica noticias en su sitio.
# Esta celda lee el mapa del sitio (sitemap) de la Municipalidad y del Gobierno provincial, se queda con las noticias
# cuyo título habla de lluvia, temporal, anegamientos, desagües, evacuados, etc., las baja y guarda:
#   - noticias.csv: sitio, fecha, título, dirección, milímetros mencionados, párrafos sobre agua.
#   - textos/: el texto de cada noticia.
# Imprime cuántas direcciones encontró en cada sitio: si un sitio da 0, mandame lo que imprime.
# Tarda 10 a 40 minutos. Al final baja noticias_capital.zip al celular.
import os, re, io, gzip, time, zipfile, hashlib, datetime as dt
from concurrent.futures import ThreadPoolExecutor
import requests, pandas as pd
from html.parser import HTMLParser

SITIOS = {
    "municipio": ["https://ciudaddecorrientes.gov.ar/sitemap.xml", "https://www.ciudaddecorrientes.gov.ar/sitemap.xml",
                  "https://ciudaddecorrientes.gov.ar/sitemap_index.xml", "https://ciudaddecorrientes.gov.ar/robots.txt"],
    "provincia": ["https://www.corrientes.gob.ar/sitemap.xml", "https://corrientes.gob.ar/sitemap.xml",
                  "https://www.corrientes.gob.ar/sitemap_index.xml", "https://www.corrientes.gob.ar/robots.txt"],
}
TITULO = re.compile(r"lluvi|temporal|tormenta|aneg|inund|desag|pluvial|evacuad|precipitac|mil[ií]metro|canal|bombeo|"
                    r"emergencia-h[ií]drica|crecida|creciente|riachuelo|alcantarill|escurrimiento", re.I)
H = {"User-Agent": "Mozilla/5.0 (investigacion academica)"}
OUT = "noticias_capital"; os.makedirs(f"{OUT}/textos", exist_ok=True)
MM = re.compile(r"(\d{1,3}(?:[.,]\d)?)\s*(?:mil[ií]metros|mm\b)", re.I)
AGUA = re.compile(r"lluvi|precipita|mil[ií]metro|aneg|inund|evacuad|desag|canal|bombeo|temporal|tormenta|calles?\b|barrio", re.I)
def log(m): print(m, flush=True)
ses = requests.Session(); ses.headers.update(H)


def get(u, t=60):
    for i in range(3):
        try:
            r = ses.get(u, timeout=t)
            if r.status_code == 200: return r
            if r.status_code in (403, 404, 410): return None
        except Exception:
            pass
        time.sleep(3 * (i + 1))
    return None


def leer_sitemap(u, vistos, urls, prof=0):
    if u in vistos or prof > 4 or len(vistos) > 3000: return
    vistos.add(u); r = get(u)
    if r is None: return
    c = r.content
    if u.endswith(".gz") or c[:2] == b"\x1f\x8b":
        try: c = gzip.decompress(c)
        except Exception: pass
    txt = c.decode("utf-8", "ignore")
    if u.endswith("robots.txt"):
        for s in re.findall(r"(?im)^sitemap:\s*(\S+)", txt): leer_sitemap(s, vistos, urls, prof + 1)
        return
    locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", txt)
    mods = re.findall(r"<lastmod>\s*([^<\s]+)\s*</lastmod>", txt)
    if "<sitemapindex" in txt:
        for l in locs: leer_sitemap(l, vistos, urls, prof + 1)
    else:
        for i, l in enumerate(locs): urls[l] = mods[i] if i < len(mods) and len(mods) == len(locs) else ""


class Texto(HTMLParser):
    def __init__(self):
        super().__init__(); self.partes, self.skip, self.titulo, self.en_t = [], 0, "", False; self.meta = {}
    def handle_starttag(self, tag, a):
        a = dict(a)
        if tag in ("script", "style", "nav", "footer", "header", "noscript"): self.skip += 1
        if tag == "title": self.en_t = True
        if tag == "meta" and a.get("property", a.get("name", "")) in ("article:published_time", "og:title", "date", "dc.date"):
            self.meta[a.get("property", a.get("name"))] = a.get("content", "")
        if tag == "time" and a.get("datetime"): self.meta.setdefault("time", a["datetime"])
        if tag in ("p", "br", "div", "li", "h1", "h2", "h3"): self.partes.append("\n")
    def handle_endtag(self, tag):
        if tag in ("script", "style", "nav", "footer", "header", "noscript") and self.skip: self.skip -= 1
        if tag == "title": self.en_t = False
    def handle_data(self, d):
        if self.en_t: self.titulo += d
        elif not self.skip: self.partes.append(d)


def fecha_de(u, meta, lastmod, texto):
    for k in ("article:published_time", "time", "date", "dc.date"):
        if meta.get(k): return meta[k][:10]
    m = re.search(r"/(20\d\d)[/-](\d{1,2})[/-](\d{1,2})", u)
    if m: return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    meses = {m: i + 1 for i, m in enumerate("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split())}
    m = re.search(r"(\d{1,2}) de (" + "|".join(meses) + r") de (20\d\d)", texto[:3000], re.I)
    if m: return f"{m.group(3)}-{meses[m.group(2).lower()]:02d}-{int(m.group(1)):02d}"
    return lastmod[:10]


def bajar(item):
    sitio, u, lastmod = item
    f = f"{OUT}/textos/{hashlib.md5(u.encode()).hexdigest()[:12]}.txt"
    if os.path.exists(f): return None
    r = get(u)
    if r is None or "html" not in r.headers.get("content-type", ""): return None
    p = Texto()
    try: p.feed(r.text)
    except Exception: pass
    txt = re.sub(r"\n\s*\n+", "\n\n", re.sub(r"[ \t]+", " ", "".join(p.partes))).strip()
    fecha = fecha_de(u, p.meta, lastmod, txt)
    tit = (p.meta.get("og:title") or p.titulo).strip()
    open(f, "w").write(f"# {u}\n# {fecha}\n# {tit}\n{txt}")
    parr = [x.strip() for x in txt.split("\n\n") if AGUA.search(x) and len(x.strip()) > 40]
    rel = " || ".join(parr)
    return {"sitio": sitio, "fecha": fecha, "titulo": tit, "url": u, "archivo": os.path.basename(f),
            "mm_mencionados": ";".join(sorted({x.replace(",", ".") for x in MM.findall(rel)}, key=float)),
            "texto_relevante": rel[:6000]}


items = []
for sitio, entradas in SITIOS.items():
    vistos, urls = set(), {}
    for e in entradas: leer_sitemap(e, vistos, urls)
    sel = [(sitio, u, m) for u, m in urls.items() if TITULO.search(u.rsplit("/", 1)[-1] or u)]
    log(f"{sitio}: {len(vistos)} mapas leídos, {len(urls)} direcciones, {len(sel)} con título sobre lluvia o agua")
    for u in list(urls)[:3]: log(f"   ej.: {u}")
    items += sel

filas = []
with ThreadPoolExecutor(6) as ex:
    for i, res in enumerate(ex.map(bajar, items)):
        if res: filas.append(res)
        if i % 100 == 0: log(f"  {i}/{len(items)} noticias revisadas")
prev = f"{OUT}/noticias.csv"
N = pd.concat(([pd.read_csv(prev)] if os.path.exists(prev) else []) + [pd.DataFrame(filas)], ignore_index=True)
if len(N):
    N = N.drop_duplicates("url").sort_values("fecha"); N.to_csv(prev, index=False)
    log(f"\n{len(N)} noticias guardadas")
    log(N.groupby([N.sitio, N.fecha.astype(str).str[:4]]).size().to_string())
zf = f"{OUT}.zip"
with zipfile.ZipFile(zf, "w", zipfile.ZIP_DEFLATED) as z:
    for raiz, _, archivos in os.walk(OUT):
        for a in archivos: z.write(os.path.join(raiz, a))
log(f"LISTO -> {zf} {os.path.getsize(zf)/1e6:.1f} MB")
try:
    from google.colab import files; files.download(zf)
except Exception:
    pass
