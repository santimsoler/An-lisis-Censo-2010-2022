# ===== CELDA 2 - OPENSTREETMAP DE TODA CORRIENTES (calles, rutas, rios, localidades, referencias, salud, escuelas) =====
# Pegar en UNA celda de Colab y ejecutar. Tarda 1 a 2 horas (unas 100 consultas a Overpass).
# Si se corta, volver a ejecutar: saltea lo que ya bajo. Al final baja corrientes_osm.zip (alrededor de 40 MB).
import os, time, json, zipfile, requests

OUT = "corrientes_osm"; os.makedirs(OUT, exist_ok=True)
H = {"User-Agent": "Mozilla/5.0 (investigacion censo Corrientes)"}
ESPEJOS = ["https://overpass.kumi.systems/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
           "https://overpass-api.de/api/interpreter"]
# departamento: (oeste, sur, este, norte del departamento, oeste, sur, este, norte de la ciudad cabecera)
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
PROV = (-59.90, -30.80, -55.55, -27.20)
SIN_PEATONAL = 'footway|steps|cycleway|bridleway|construction|proposed|platform|corridor|elevator|path'


def consultas(W, S, E, N, w, s, e, n):
    b, c = f"({S},{W},{N},{E})", f"({s},{w},{n},{e})"
    return {
        "osm_red_vial": f'[out:json][timeout:900];way["highway"]["highway"!~"{SIN_PEATONAL}"]{b};out geom tags;',
        "osm_agua_dpto": f'[out:json][timeout:900];(way["natural"="water"]{b};relation["natural"="water"]{b};'
                         f'way["waterway"~"^(river|riverbank|canal)$"]{b};relation["waterway"~"^(river|riverbank)$"]{b};);out geom tags;',
        "osm_lugares_dpto": f'[out:json][timeout:300];node["place"~"^(city|town|village|hamlet|suburb|neighbourhood)$"]{b};out tags;',
        "osm_referencias_ciudad": f'[out:json][timeout:300];(nwr["amenity"~"^(hospital|clinic|school|college|university|townhall|police|fire_station|bus_station|place_of_worship|marketplace)$"]{c};'
                                  f'nwr["leisure"~"^(park|stadium|sports_centre)$"]{c};nwr["landuse"="cemetery"]{c};);out geom tags;',
    }


def bajar(q, archivo):
    if os.path.exists(archivo) and os.path.getsize(archivo) > 50:
        return "ya estaba"
    for i, url in enumerate(ESPEJOS * 3):
        try:
            r = requests.post(url, data={"data": q}, headers=H, timeout=1000)
            if r.status_code == 200 and r.text.lstrip().startswith("{"):
                open(archivo, "w").write(r.text)
                return f"{len(r.json()['elements'])} elementos"
            print("     ", r.status_code, url.split("/")[2])
        except Exception as ex:
            print("     ", type(ex).__name__, url.split("/")[2])
        time.sleep(20 + 10 * i)
    return "FALLO"


for d, bb in DPTOS.items():
    os.makedirs(f"{OUT}/{d}", exist_ok=True)
    for nom, q in consultas(*bb).items():
        print(d, nom, bajar(q, f"{OUT}/{d}/{nom}.json"), flush=True)

W, S, E, N = PROV
print("salud", bajar(f'[out:json][timeout:600];(nwr["amenity"~"hospital|clinic|doctors|health_post"]({S},{W},{N},{E});'
                     f'nwr["healthcare"]({S},{W},{N},{E}););out center tags;', f"{OUT}/osm_salud_provincia.json"))
print("escuelas", bajar(f'[out:json][timeout:600];(nwr["amenity"~"school|kindergarten|college"]({S},{W},{N},{E}););out center tags;',
                        f"{OUT}/osm_escuelas_provincia.json"))

fallos = [os.path.join(r, f) for r, _, fs in os.walk(OUT) for f in fs if os.path.getsize(os.path.join(r, f)) < 50]
print("archivos que fallaron:", len(fallos), "(si hay, volver a ejecutar la celda)")
with zipfile.ZipFile("corrientes_osm.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for r, _, fs in os.walk(OUT):
        for f in fs:
            z.write(os.path.join(r, f), os.path.relpath(os.path.join(r, f), OUT))
print("LISTO -> corrientes_osm.zip", round(os.path.getsize("corrientes_osm.zip") / 1e6, 1), "MB")
from google.colab import files
try:
    files.download("corrientes_osm.zip")
except Exception as ex:
    print("No se pudo bajar automaticamente:", ex)
print("Si no se descarga: icono de carpeta a la izquierda -> corrientes_osm.zip -> tres puntitos -> Descargar")
