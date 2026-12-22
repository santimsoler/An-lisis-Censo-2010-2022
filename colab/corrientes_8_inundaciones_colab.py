# ===== CELDA 8 - CORRIENTES: HISTORIAL DE INUNDACIONES (radar Sentinel-1, altura de los rios y lluvia) =====
# Pegar en UNA celda de Colab y ejecutar. Por defecto hace Goya y Corrientes (capital): 20 a 40 minutos cada una.
# Para otras ciudades, cambiar la lista CIUDADES (los nombres estan abajo, en CAJAS), o poner CIUDADES = "todas".
# Si se corta, volver a ejecutar: saltea las pasadas que ya bajo y completa las que faltan. Cada ciudad deja su zip
# y se baja al celular al terminar.
# Baja, sin cuentas ni claves:
#  1) Sentinel-1 (radar, ve a traves de las nubes), todas las pasadas desde 2015, de Microsoft Planetary Computer.
#     No guarda la imagen: guarda por pasada una mascara de agua de 10 m con tres umbrales (-15, -18 y -21 dB).
#  2) Lluvia diaria y horaria desde 2014 (Open-Meteo, reanalisis ERA5).
#  3) Altura de los rios en los hidrometros cercanos (API del INA, Alerta Hidrologico), lo que haya.
import subprocess, sys
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pystac-client", "planetary-computer", "rasterio", "scipy"], check=False)
import os, io, json, time, zipfile, datetime as dt, math
import numpy as np, pandas as pd, requests, rasterio
from rasterio.vrt import WarpedVRT
from rasterio.transform import from_origin
from rasterio.enums import Resampling
from scipy.ndimage import median_filter
import pystac_client, planetary_computer
from pyproj import Transformer

CIUDADES = ["Goya", "Corrientes"]
DESDE, HASTA = "2015-01-01", dt.date.today().isoformat()
H = {"User-Agent": "Mozilla/5.0 (investigacion censo Corrientes)"}
CAJAS = {   # oeste, sur, este, norte (area urbana con 1,5 km de margen)
    "Corrientes": (-58.8722, -27.5689, -58.6481, -27.3906),
    "Goya": (-59.3730, -29.2522, -59.1802, -29.0885),
    "Paso de los Libres": (-57.2370, -29.7567, -57.0580, -29.5900),
    "Mercedes": (-58.3162, -29.4016, -57.9976, -29.1224),
    "Curuzú Cuatiá": (-58.1038, -29.8265, -58.0004, -29.7565),
    "Bella Vista": (-59.0767, -28.5485, -58.9914, -28.4727),
    "Gobernador Ingeniero Valentín Virasoro": (-56.1894, -28.1523, -55.9880, -27.9831),
    "Monte Caseros": (-57.7030, -30.2836, -57.6056, -30.1936),
    "Santo Tomé": (-56.0975, -28.6426, -55.9848, -28.5131),
    "Esquina": (-59.5544, -30.0570, -59.4890, -29.9789),
    "Ituzaingó": (-56.7522, -27.6368, -56.6405, -27.5222),
    "Saladas": (-58.7004, -28.2904, -58.4536, -28.1932),
    "San Luis del Palmar": (-58.5951, -27.5754, -58.4922, -27.4679),
    "Santa Lucía": (-59.1441, -29.0273, -59.0719, -28.9578),
    "Empedrado": (-58.8358, -27.9803, -58.7702, -27.9239),
    "Santa Rosa": (-58.1667, -28.3307, -58.0536, -28.2052),
    "San Roque": (-58.7441, -28.6034, -58.6804, -28.5507),
    "Mburucuyá": (-58.2596, -28.0719, -58.2001, -28.0198),
    "La Cruz": (-56.6751, -29.1987, -56.6138, -29.1507),
    "Itatí": (-58.3587, -27.3312, -58.1371, -27.2509),
    "Sauce": (-58.8200, -30.1127, -58.7598, -30.0559),
    "Mocoretá": (-57.9977, -30.6387, -57.9383, -30.5969),
    "Alvear": (-56.5782, -29.1282, -56.5044, -29.0665),
    "Paso de la Patria": (-58.6516, -27.4058, -58.4806, -27.2824),
    "Nuestra Señora del Rosario de Caá Catí": (-57.6560, -27.7739, -57.5936, -27.7263),
    "Lavalle": (-59.2079, -29.0537, -59.1566, -29.0068),
    "San Miguel": (-57.6169, -28.0194, -57.5633, -27.9728),
    "Concepción del Yaguareté Corá": (-57.9203, -28.4137, -57.7946, -28.2581),
    "Riachuelo": (-58.7831, -27.6032, -58.7165, -27.5407),
    "Itá Ibaté": (-57.4887, -27.6949, -57.2122, -27.4080),
    "Perugorría": (-58.6364, -29.3635, -58.5744, -29.3116),
    "San Lorenzo": (-58.9104, -28.2532, -58.7010, -28.1001),
    "San Cosme": (-58.5375, -27.3951, -58.4845, -27.3494),
    "Santa Ana de los Guácaras": (-58.6943, -27.4891, -58.5821, -27.4081),
    "Chavarría": (-58.6411, -29.0019, -58.4106, -28.7298),
    "Colonia Liebig": (-55.9136, -27.9349, -55.8006, -27.8727),
    "San Carlos": (-55.9516, -27.7981, -55.8557, -27.6303),
    "9 de Julio": (-58.9241, -28.9379, -58.7082, -28.7484),
    "Gobernador Martínez": (-58.9615, -28.9302, -58.9122, -28.8934),
    "Loreto": (-57.4146, -27.9194, -57.1692, -27.7469),
    "Juan Pujol": (-57.9329, -30.4911, -57.7483, -30.3324),
    "Mariano Indalecio Loza (Estación Justino Solari)": (-58.2206, -29.3991, -58.1692, -29.3548),
    "Pueblo Libertador": (-59.4342, -30.2560, -59.2984, -30.1869),
    "Yapeyú": (-56.8860, -29.5119, -56.7891, -29.4095),
}
def log(m): print(m, flush=True)
def slug(n): return "".join(c for c in n.lower().replace(" ", "_") if c.isalnum() or c == "_")[:30]


def grilla(caja):
    o, s_, e, n = caja
    lon0 = (o + e) / 2
    epsg = 32700 + int((lon0 + 180) // 6) + 1                      # UTM sur de la zona de la ciudad
    tr = Transformer.from_crs(4326, epsg, always_xy=True)
    xs, ys = tr.transform([o, e, o, e], [s_, s_, n, n])
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    w, h = int(math.ceil((x1 - x0) / 10)), int(math.ceil((y1 - y0) / 10))
    return epsg, from_origin(x0, y1, 10, 10), w, h


def radar(nombre, caja, OUT):
    epsg, transf, w, h = grilla(caja)
    json.dump({"epsg": epsg, "transform": list(transf)[:6], "ancho": w, "alto": h, "caja": caja,
               "umbrales_db": {"bit1": -15, "bit2": -18, "bit4": -21}, "bit128": "sin dato"},
              open(f"{OUT}/grilla.json", "w"), indent=1)
    cat = pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1")   # se firma cada imagen al usarla
    items = list(cat.search(collections=["sentinel-1-rtc"], bbox=caja, datetime=f"{DESDE}/{HASTA}").items())
    log(f"  {len(items)} pasadas de Sentinel-1")
    os.makedirs(f"{OUT}/s1", exist_ok=True)
    meta = []
    for i, it in enumerate(sorted(items, key=lambda x: x.datetime)):
        f = f"{OUT}/s1/{it.datetime:%Y%m%d_%H%M%S}_{it.id.split('_')[-2]}.npz"   # un archivo por cuadro (dos cuadros pueden tener el mismo minuto)
        p = it.properties
        meta.append({"archivo": os.path.basename(f), "fecha": it.datetime.isoformat(), "plataforma": p.get("platform"),
                     "orbita": p.get("sat:orbit_state"), "orbita_relativa": p.get("sat:relative_orbit")})
        if os.path.exists(f): continue
        for intento in range(3):
            try:
                href = planetary_computer.sign(it.assets["vv"].href)   # firma nueva: la anterior vence en una hora
                with rasterio.open(href) as src, WarpedVRT(src, crs=f"EPSG:{epsg}", transform=transf, width=w, height=h,
                                                           resampling=Resampling.bilinear, nodata=0) as v:
                    a = v.read(1).astype("float32")
                break
            except Exception as e:
                a = None; time.sleep(5 * (intento + 1))
                if intento == 2: log(f"    fallo {it.id}: {type(e).__name__}")
        if a is None: continue
        sin = ~(a > 0)
        db = 10 * np.log10(np.where(sin, 1, a))
        db = median_filter(db, size=3)                             # saca el moteado del radar
        m = (db < -15).astype("uint8") | ((db < -18).astype("uint8") << 1) | ((db < -21).astype("uint8") << 2)
        m[sin] = 128
        np.savez_compressed(f, m=m)
        meta[-1]["pct_valido"] = round(100 * (1 - sin.mean()), 1)
        if i % 25 == 0: log(f"    {i + 1}/{len(items)} {it.datetime:%Y-%m-%d}")
    pd.DataFrame(meta).to_csv(f"{OUT}/s1_pasadas.csv", index=False)
    hechas = sum(os.path.exists(f"{OUT}/s1/{m['archivo']}") for m in meta)
    log(f"  radar: {hechas} de {len(meta)} pasadas bajadas" + ("" if hechas == len(meta) else " (volver a ejecutar para completar)"))


def lluvia(nombre, caja, OUT):
    f = f"{OUT}/lluvia_diaria.csv"
    if os.path.exists(f): return
    lat, lon = (caja[1] + caja[3]) / 2, (caja[0] + caja[2]) / 2
    for intento in range(3):
        try:
            r = requests.get("https://archive-api.open-meteo.com/v1/archive", headers=H, timeout=300, params={
                "latitude": round(lat, 4), "longitude": round(lon, 4), "start_date": "2014-01-01",
                "end_date": (dt.date.today() - dt.timedelta(days=6)).isoformat(),
                "daily": "precipitation_sum,precipitation_hours", "hourly": "precipitation",
                "timezone": "America/Argentina/Buenos_Aires"})
            if r.status_code == 200: break
            log(f"    lluvia {r.status_code}")
        except Exception as e:
            log(f"    lluvia error {type(e).__name__}")
        time.sleep(10 * (intento + 1))
    else:
        return
    j = r.json()
    pd.DataFrame(j["daily"]).to_csv(f, index=False)
    hh = pd.DataFrame(j["hourly"]); hh["fecha"] = hh.time.str[:10]
    g = hh.groupby("fecha").precipitation
    pd.DataFrame({"max_1h": g.max(), "max_3h": hh.precipitation.rolling(3).sum().groupby(hh.fecha).max()}).to_csv(f"{OUT}/lluvia_intensidad.csv")
    log(f"  lluvia: {len(j['daily']['time'])} dias")


SERIES_INA = None
def rios(nombre, caja, OUT):
    global SERIES_INA
    f = f"{OUT}/rios_series.csv"
    if os.path.exists(f): return
    if SERIES_INA is None:
        SERIES_INA = []
        for var in (2, 39):                                        # alturas hidrometricas (instantanea y media diaria)
            try:
                r = requests.get("https://alerta.ina.gob.ar/a5/obs/puntual/series", headers=H, timeout=180,
                                 params={"format": "geojson", "var_id": var, "GeneralCategory": "Hydrology", "data_availability": "h"})
                for ft in r.json().get("features", []):
                    pr, co = ft.get("properties", {}), (ft.get("geometry") or {}).get("coordinates") or [None, None]
                    SERIES_INA.append({"series_id": pr.get("id") or pr.get("series_id"), "estacion": pr.get("nombre"), "rio": pr.get("rio"),
                                       "var_id": pr.get("var_id"), "proc_id": pr.get("proc_id"), "unidad": pr.get("unidad"),
                                       "lon": co[0], "lat": co[1]})
            except Exception as e:
                log(f"    INA var {var}: {type(e).__name__}")
        log(f"  INA: {len(SERIES_INA)} series de altura con historia en todo el pais")
    lat, lon = (caja[1] + caja[3]) / 2, (caja[0] + caja[2]) / 2
    cerca = [s for s in SERIES_INA if s["lat"] is not None and
             math.hypot((s["lon"] - lon) * 96, (s["lat"] - lat) * 111) < 30]
    pd.DataFrame(cerca).to_csv(f, index=False)
    for s in cerca:
        g = f"{OUT}/rio_{s['series_id']}.csv"
        if os.path.exists(g): continue
        try:
            r = requests.get("https://alerta.ina.gob.ar/a5/getObservaciones", headers=H, timeout=300, params={
                "tipo": "puntual", "series_id": s["series_id"], "timestart": "2010-01-01", "timeend": dt.date.today().isoformat(),
                "format": "csvless", "no_id": "true"})
            if r.status_code == 200 and len(r.text) > 50:
                open(g, "w").write(r.text); log(f"    {s['estacion']} ({s['rio']}) serie {s['series_id']}: {r.text.count(chr(10))} datos")
            else:
                log(f"    {s['estacion']} serie {s['series_id']}: {r.status_code}")
        except Exception as e:
            log(f"    {s['estacion']}: {type(e).__name__}")
    if not cerca: log("  no hay hidrometros del INA a menos de 30 km")


lista = list(CAJAS) if CIUDADES == "todas" else CIUDADES
for nombre in lista:
    caja = CAJAS[nombre]; OUT = f"inundaciones_{slug(nombre)}"; zf = OUT + ".zip"
    os.makedirs(OUT, exist_ok=True)
    log(f"\n===== {nombre} =====")
    lluvia(nombre, caja, OUT)
    rios(nombre, caja, OUT)
    radar(nombre, caja, OUT)
    with zipfile.ZipFile(zf, "w", zipfile.ZIP_DEFLATED) as z:
        for raiz, _, archivos in os.walk(OUT):
            for a in archivos: z.write(os.path.join(raiz, a))
    log(f"LISTO -> {zf} {os.path.getsize(zf) / 1e6:.1f} MB")
    try:
        from google.colab import files; files.download(zf)
    except Exception:
        pass
print("\nSi algun zip no se descargo: icono de carpeta a la izquierda -> el zip -> tres puntitos -> Descargar")
