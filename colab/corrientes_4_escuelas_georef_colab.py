# ===== CELDA 4 - ESCUELAS CON COORDENADAS (Georef) - LOS 25 DEPARTAMENTOS DE CORRIENTES =====
# Usa la misma consulta que funciono con Goya (api v2.0, provincia + departamento). Tarda 2 a 5 minutos.
# Al final baja corrientes_escuelas.zip (menos de 1 MB).
import os, time, json, zipfile, requests
OUT = "corrientes_escuelas"; os.makedirs(OUT, exist_ok=True)
H = {"User-Agent": "Mozilla/5.0 (investigacion censo Corrientes)"}
DPTOS = ['Bella Vista', 'Berón de Astrada', 'Capital', 'Concepción', 'Curuzú Cuatiá', 'Empedrado', 'Esquina',
         'General Alvear', 'General Paz', 'Goya', 'Itatí', 'Ituzaingó', 'Lavalle', 'Mburucuyá', 'Mercedes',
         'Monte Caseros', 'Paso de los Libres', 'Saladas', 'San Cosme', 'San Luis del Palmar', 'San Martín',
         'San Miguel', 'San Roque', 'Santo Tomé', 'Sauce']
URLS = ["https://apis.datos.gob.ar/georef/api/v2.0/establecimientos-educativos",
        "https://apis.datos.gob.ar/georef/api/establecimientos-educativos"]
total = 0
for d in DPTOS:
    f = f"{OUT}/georef_{d.replace(' ', '_')}.json"
    if os.path.exists(f):
        print("ya estaba", d); continue
    ok = False
    for url in URLS:
        for i in range(3):
            try:
                r = requests.get(url, params={"provincia": "Corrientes", "departamento": d, "max": 5000}, headers=H, timeout=120)
                if r.status_code == 200:
                    js = r.json(); n = len(js.get("establecimientos_educativos", js.get("establecimientos", [])))
                    open(f, "w").write(r.text); print(f"{d:22s} {n} escuelas"); total += n; ok = True
                    break
                print("   ", r.status_code, url.split("/api/")[1], d)
            except Exception as e:
                print("   ", type(e).__name__, d)
            time.sleep(3 * (i + 1))
        if ok:
            break
    if not ok:
        print(d, "FALLO (volver a ejecutar la celda)")
print("escuelas bajadas en esta corrida:", total)
with zipfile.ZipFile("corrientes_escuelas.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for f in os.listdir(OUT):
        z.write(os.path.join(OUT, f), f)
from google.colab import files
try:
    files.download("corrientes_escuelas.zip")
except Exception as e:
    print("No se pudo bajar automaticamente:", e)
print("Si no se descarga: icono de carpeta a la izquierda -> corrientes_escuelas.zip -> tres puntitos -> Descargar")
