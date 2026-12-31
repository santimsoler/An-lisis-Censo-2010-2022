# ===== CELDA 15 - GOYA: BOLETINES DE PRENSA DE LA MUNICIPALIDAD (2017-2026): LLUVIAS, ANEGAMIENTOS Y BARRIOS =====
# Busca día por día el PDF del boletín en goya.gob.ar (el nombre del archivo cambió con los años, se prueban las variantes),
# lo lee y guarda:
#   - boletines.csv: fecha, dirección del PDF, milímetros mencionados, barrios nombrados en párrafos sobre lluvia o agua,
#     y los párrafos relevantes (lluvia, anegamiento, evacuados, bombeo, desagües, crecida, río).
#   - textos/: el texto completo de cada boletín (para revisar después).
# Tarda 30 a 60 minutos. Si se corta, volver a ejecutar: saltea lo ya hecho. Al final baja boletines_goya.zip al celular.
import subprocess, sys
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pypdf"], check=False)
import os, re, io, json, time, zipfile, datetime as dt, unicodedata
from concurrent.futures import ThreadPoolExecutor
import requests, pandas as pd
from pypdf import PdfReader

DESDE = dt.date(2017, 1, 1)
HASTA = dt.date.today()
OUT = "boletines_goya"; os.makedirs(f"{OUT}/textos", exist_ok=True)
H = {"User-Agent": "Mozilla/5.0 (investigacion academica)"}
BASE = "https://goya.gob.ar/sites/default/files/"
PREFIJOS = ["boletin_muncipal_", "boletin_municipal_de_goya_", "boletin_municipal_"]
SUFIJOS = ["", "_0", "_1", "-", "-_1", "_autoguardado", "-_0", "_2"]
BARRIOS = ['100 viviendas CGT', '100 viviendas Santa Ana', '102 viviendas', '126 viviendas', '17 de agosto', '25 de mayo',
           '25 de octubre', '65 viviendas', '9 de julio', '96 viviendas', '99 viviendas', 'Aeroclub', 'Arco Iris', 'Mariano Moreno',
           'Bartolomé Mitre', 'Centro', 'Coembota', 'Coquin Carrea', 'Costa de las Rosas', 'Cruz del Sur', 'Rosembaun', 'Marincovich',
           'Esperanza', 'Estrella del Sur', 'Francisco I', 'Francisco 1', 'Francisco Primero', 'Francisco Palau', 'San Martín',
           'Gruta de Lourdes', 'Héroes de Malvinas', 'Independencia', 'Jardín', 'Alberdi', 'Juan XXIII', 'La Rotonda', 'Laguna Bosco',
           'Leandro N. Alem', 'Leandro Alem', 'Los Chacales', 'Eucaliptus', 'Golondrinas', 'Madre Teresa', 'Malvinas Argentinas',
           'Manuel Belgrano', 'Manuel Pando', 'Matadero', 'Mauricio Valenzuela', 'Medalla Milagrosa', 'Devoto', 'Plácido Martínez',
           'Prefectura', 'Primero de Mayo', '1° de Mayo', 'Puerto Boca', 'Puerto Goya', 'Remanso', 'Resurrección', 'Sagrado Corazón',
           'San Francisco de Asís', 'San Ramón', 'Santa Catalina', 'Santa Clara', 'Santa Lucía', 'Santiago de Hoz', 'Sargento Cabral',
           'Sarmiento', 'Santa Rosa de Lima', 'Villa Orestina', 'Scofano', 'Villa Vital', 'Villa del Rosario', 'Virgen de Itatí',
           'Itatí', 'Virgen de Luján', 'Yapeyú', 'Ñanderoga', 'Ñapinda', 'Arroyo Soto', 'Costa Surubí', 'Laguna Sirena',
           'Ex vías', 'Ruta 12', 'Avenida Neustadt', 'Neustadt', 'Mazzanti', 'Juan E. Martínez', 'Esteban Arroyo']
CLAVES = re.compile(r"lluvi|precipita|mil[ií]metro|\bmm\b|pluvi[oó]metro|aneg|inund|evacuad|bombeo|bomba|desag[uü]|alcantarill|"
                    r"canal(es)?\b|crecid|creciente|altura del r[ií]o|nivel del r[ií]o|defensa|temporal|tormenta", re.I)
MM = re.compile(r"(\d{1,3}(?:[.,]\d)?)\s*(?:mil[ií]metros|mm\b)", re.I)
def log(m): print(m, flush=True)
def sin_tilde(s): return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
BARRIOS_N = [(b, sin_tilde(b)) for b in BARRIOS]


def candidatos(d):
    fechas = [f"{d:%d-%m-%y}", f"{d.day}-{d:%m-%y}", f"{d:%d-%m-%Y}"]
    pref = PREFIJOS if d.year >= 2022 else [PREFIJOS[1], PREFIJOS[0], PREFIJOS[2]]
    base = [p + f for p in pref[:2] for f in fechas[:2]]
    if d.weekday() >= 5: return [b + ".pdf" for b in base]          # fines de semana: pocas variantes
    return [b + s + ".pdf" for s in SUFIJOS for b in base] + [p + fechas[2] + s + ".pdf" for p in pref for s in SUFIJOS[:3]]


ses = requests.Session(); ses.headers.update(H)
def bajar_dia(d):
    f_txt = f"{OUT}/textos/{d:%Y-%m-%d}.txt"
    if os.path.exists(f_txt) or os.path.exists(f_txt + ".no"): return None
    for nom in candidatos(d):
        for intento in range(2):
            try:
                r = ses.get(BASE + nom, timeout=60)
                break
            except Exception:
                time.sleep(3); r = None
        if r is not None and r.status_code == 200 and r.content[:4] == b"%PDF":
            try:
                txt = "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(r.content)).pages)
            except Exception as e:
                txt = f"[no se pudo leer el PDF: {type(e).__name__}]"
            open(f_txt, "w").write(f"# {BASE + nom}\n" + txt)
            return d
    open(f_txt + ".no", "w").write("")
    return None


dias = [DESDE + dt.timedelta(days=i) for i in range((HASTA - DESDE).days + 1)]
log(f"buscando boletines de {len(dias)} días ({DESDE} a {HASTA})")
hechos = 0
with ThreadPoolExecutor(12) as ex:
    for i, res in enumerate(ex.map(bajar_dia, dias)):
        if res: hechos += 1
        if i % 200 == 0: log(f"  {dias[i]}: {hechos} boletines nuevos hasta ahora")

filas = []
for f in sorted(os.listdir(f"{OUT}/textos")):
    if not f.endswith(".txt"): continue
    txt = open(f"{OUT}/textos/{f}").read(); url = txt.split("\n", 1)[0][2:]
    plano = re.sub(r"[ \t]+", " ", txt)
    parr = [p.strip() for p in re.split(r"\n\s*\n|(?<=\.)\n", plano) if CLAVES.search(p) and len(p.strip()) > 40]
    rel = " || ".join(parr)
    mm = sorted({float(x.replace(",", ".")) for x in MM.findall(rel)})
    rel_n = sin_tilde(rel)
    barrios = sorted({b for b, bn in BARRIOS_N if re.search(r"\b" + re.escape(bn) + r"\b", rel_n)})
    filas.append({"fecha": f[:10], "url": url, "parrafos_agua": len(parr), "mm_mencionados": ";".join(f"{x:g}" for x in mm),
                  "barrios_en_parrafos_agua": ";".join(barrios), "anegamiento": bool(re.search(r"aneg|inund|evacuad", rel, re.I)),
                  "texto_relevante": rel[:6000]})
B = pd.DataFrame(filas); B.to_csv(f"{OUT}/boletines.csv", index=False)
log(f"\n{len(B)} boletines leídos; con párrafos sobre lluvia o agua: {(B.parrafos_agua > 0).sum()}; "
    f"con anegamientos o evacuados: {B.anegamiento.sum()}")
if len(B):
    log(B.groupby(B.fecha.str[:4]).size().to_string())
zf = f"{OUT}.zip"
with zipfile.ZipFile(zf, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(f"{OUT}/boletines.csv")
    for f in os.listdir(f"{OUT}/textos"):
        if f.endswith(".txt"): z.write(f"{OUT}/textos/{f}")
log(f"LISTO -> {zf} {os.path.getsize(zf)/1e6:.1f} MB")
try:
    from google.colab import files; files.download(zf)
except Exception:
    pass
