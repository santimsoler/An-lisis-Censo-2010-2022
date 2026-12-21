# ===== CELDA 5 - BARRIOS DE TODA CORRIENTES: OpenStreetMap (por departamento) + RENABAP (barrios populares) =====
# Pegar en UNA celda de Colab y ejecutar. Tarda 20 a 40 minutos. Si se corta, volver a ejecutar: saltea lo que ya bajo.
# Al final baja corrientes_barrios.zip. (Las ordenanzas del HCD de Goya y las PNC del BESS siguen en la celda de barrios de Goya.)
import os, time, json, requests

OUT = "corrientes_barrios"; os.makedirs(OUT, exist_ok=True)
H = {"User-Agent": "Mozilla/5.0 (investigacion censo Corrientes)"}
ESPEJOS = ["https://overpass.kumi.systems/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
           "https://overpass-api.de/api/interpreter"]
DPTOS = {
    18007: (-59.135, -28.8182, -58.6597, -28.1721, -59.0714, -28.545, -58.9967, -28.4762),
    18014: (-57.876, -27.6511, -57.387, -27.331, -57.6995, -27.6155, -57.5138, -27.4907),
    18021: (-58.8835, -27.6758, -58.6261, -27.3642, -58.867, -27.5654, -58.6533, -27.3941),
    18028: (-58.5481, -28.8328, -57.6047, -27.9713, -58.1614, -28.3272, -58.0589, -28.2087),
    18035: (-58.9105, -30.4299, -57.6098, -29.0456, -58.0983, -29.8229, -58.0059, -29.76),
    18042: (-59.0889, -28.2234, -58.3034, -27.6027, -58.8305, -27.9768, -58.7754, -27.9275),
    18049: (-59.6711, -30.434, -58.7179, -29.4652, -59.5489, -30.0535, -59.4946, -29.9825),
    18056: (-56.7076, -29.1162, -56.2897, -28.4297, -56.5728, -29.1247, -56.5098, -29.07),
    18063: (-58.3037, -28.0093, -57.2252, -27.4144, -57.6508, -27.7704, -57.5988, -27.7298),
    18070: (-59.6595, -30.0175, -58.788, -29.0506, -59.3676, -29.2486, -59.1856, -29.0921),
    18077: (-58.3589, -27.4434, -57.742, -27.2533, -58.3535, -27.3277, -58.1422, -27.2544),
    18084: (-57.6906, -28.5957, -55.8131, -27.3062, -56.747, -27.6332, -56.6457, -27.5257),
    18091: (-59.2379, -29.2592, -58.6001, -28.7688, -59.1387, -29.0238, -59.0773, -28.9613),
    18098: (-58.4415, -28.215, -57.9195, -27.8112, -58.2543, -28.0683, -58.2053, -28.0233),
    18105: (-58.6015, -29.7443, -57.1644, -28.4994, -58.3108, -29.3981, -58.003, -29.1259),
    18112: (-58.0819, -30.7237, -57.5588, -29.8197, -57.6974, -30.2801, -57.6112, -30.1971),
    18119: (-57.7042, -30.1788, -56.8386, -29.177, -57.2315, -29.7532, -57.0635, -29.5935),
    18126: (-59.0336, -28.5096, -58.3175, -27.9747, -58.6951, -28.2869, -58.4589, -28.1968),
    18133: (-58.7095, -27.5202, -58.3032, -27.2657, -58.6465, -27.4023, -58.4858, -27.286),
    18140: (-58.6684, -27.9534, -57.8311, -27.3979, -58.5899, -27.5719, -58.4974, -27.4714),
    18147: (-57.5151, -29.4983, -56.5103, -28.235, -56.6697, -29.1952, -56.6192, -29.1542),
    18154: (-57.7776, -28.4197, -56.9435, -27.4666, -57.6117, -28.0159, -57.5685, -27.9764),
    18161: (-58.99, -29.0462, -58.304, -28.3055, -58.7388, -28.5999, -58.6857, -28.5542),
    18168: (-56.8809, -28.8018, -55.6203, -27.7699, -56.1842, -28.1488, -55.9932, -27.9866),
    18175: (-59.1259, -30.2734, -58.4453, -29.6293, -58.8145, -30.1092, -58.7654, -30.0595)
}


def bajar(q, archivo):
    if os.path.exists(archivo) and os.path.getsize(archivo) > 50:
        return "ya estaba"
    for i, url in enumerate(ESPEJOS * 3):
        try:
            r = requests.post(url, data={"data": q}, headers=H, timeout=600)
            if r.status_code == 200 and r.text.lstrip().startswith("{"):
                open(archivo, "w").write(r.text)
                return f"{len(r.json()['elements'])} elementos"
            print("     ", r.status_code, url.split("/")[2])
        except Exception as ex:
            print("     ", type(ex).__name__, url.split("/")[2])
        time.sleep(20 + 10 * i)
    return "FALLO"


# 1) barrios de OpenStreetMap: lugares con nombre (puntos y poligonos), zonas residenciales con nombre y limites de barrio
for d, bb in DPTOS.items():
    W, S, E, N = bb[:4]
    b = f"({S},{W},{N},{E})"
    q = (f'[out:json][timeout:600];(nwr["place"~"^(neighbourhood|suburb|quarter|hamlet|isolated_dwelling|locality)$"]{b};'
         f'way["landuse"="residential"]["name"]{b};relation["landuse"="residential"]["name"]{b};'
         f'relation["boundary"="administrative"]["admin_level"~"^(8|9|10)$"]{b};); out geom tags;')
    print(d, "barrios OSM", bajar(q, f"{OUT}/osm_barrios_{d}.json"), flush=True)

# 2) RENABAP: barrios populares de la provincia (poligonos oficiales)
if not os.path.exists(f"{OUT}/renabap_corrientes.geojson"):
    try:
        r = requests.get("https://datos.gob.ar/api/3/action/package_search", params={"q": "barrios populares RENABAP", "rows": 20},
                         headers=H, timeout=120)
        for p in r.json()["result"]["results"]:
            for res in p["resources"]:
                u = res.get("url") or ""
                if not (res.get("format", "").lower() in ("geojson", "json") or u.lower().endswith((".geojson", ".json"))):
                    continue
                g = requests.get(u, headers=H, timeout=600)
                if g.status_code == 200 and g.text.lstrip().startswith("{"):
                    feats = [f for f in g.json().get("features", [])
                             if "corrientes" in json.dumps(f.get("properties", {}), ensure_ascii=False).lower()]
                    if feats:
                        json.dump({"type": "FeatureCollection", "features": feats},
                                  open(f"{OUT}/renabap_corrientes.geojson", "w"), ensure_ascii=False)
                        print("RENABAP Corrientes:", len(feats), "barrios populares de", u)
                        break
            if os.path.exists(f"{OUT}/renabap_corrientes.geojson"):
                break
    except Exception as e:
        print("RENABAP fallo:", type(e).__name__, e)

import zipfile
fallos = [f for f in os.listdir(OUT) if os.path.getsize(os.path.join(OUT, f)) < 50]
print("archivos que fallaron:", len(fallos), "(si hay, volver a ejecutar la celda)")
with zipfile.ZipFile("corrientes_barrios.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for f in os.listdir(OUT):
        z.write(os.path.join(OUT, f), f)
print("LISTO -> corrientes_barrios.zip", round(os.path.getsize("corrientes_barrios.zip") / 1e6, 1), "MB")
from google.colab import files
try:
    files.download("corrientes_barrios.zip")
except Exception as ex:
    print("No se pudo bajar automaticamente:", ex)
print("Si no se descarga: icono de carpeta a la izquierda -> corrientes_barrios.zip -> tres puntitos -> Descargar")
