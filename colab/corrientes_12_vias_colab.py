# ===== CELDA 12 - VIAS DEL TREN (activas, en desuso y abandonadas) EN GOYA Y CORRIENTES CAPITAL =====
# Pegar en UNA celda de Colab y ejecutar. Tarda 1 a 5 minutos. Al final baja corrientes_vias.zip.
import os, time, json, zipfile, requests
H = {"User-Agent": "Mozilla/5.0 (investigacion academica)", "Accept": "*/*"}
ESPEJOS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter",
           "https://maps.mail.ru/osm/tools/overpass/api/interpreter", "https://overpass.private.coffee/api/interpreter"]
CAJAS = {"goya": (-29.30, -59.45, -29.05, -59.10), "corrientes": (-27.60, -58.90, -27.36, -58.60)}   # sur, oeste, norte, este
OUT = "corrientes_vias"; os.makedirs(OUT, exist_ok=True)
for nombre, (s, w, n, e) in CAJAS.items():
    f = f"{OUT}/vias_{nombre}.json"
    if os.path.exists(f): continue
    q = (f'[out:json][timeout:300];(way["railway"]({s},{w},{n},{e});way["abandoned:railway"]({s},{w},{n},{e});'
         f'way["disused:railway"]({s},{w},{n},{e});way["historic"="railway"]({s},{w},{n},{e}););out geom tags;')
    for i, url in enumerate(ESPEJOS * 3):
        try:
            r = requests.post(url, data={"data": q}, headers=H, timeout=400)
            if r.status_code == 200 and r.text.lstrip().startswith("{"):
                open(f, "w").write(r.text); print(nombre, len(r.json()["elements"]), "tramos de via"); break
            print("  ", r.status_code, url.split("/")[2])
        except Exception as ex:
            print("  ", type(ex).__name__, url.split("/")[2])
        time.sleep(15 + 5 * i)
with zipfile.ZipFile("corrientes_vias.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for a in os.listdir(OUT): z.write(f"{OUT}/{a}")
print("LISTO -> corrientes_vias.zip")
try:
    from google.colab import files; files.download("corrientes_vias.zip")
except Exception:
    pass
