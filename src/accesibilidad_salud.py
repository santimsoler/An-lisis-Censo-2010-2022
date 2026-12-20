# -*- coding: utf-8 -*-
"""
Acceso a la salud PUBLICA en el departamento Goya: distancia por calles y caminos desde cada vivienda (techos Overture)
a tres niveles de atencion, cruzada con la poblacion sin obra social ni plan (censo 2022).
Niveles (tipologia REFES):
  1 = Hospital Regional (alto riesgo con terapia intensiva)
  2 = hospital + centros con atencion medica diaria y especialidades (CIC, CAPS grandes)
  3 = cualquier efector publico con atencion medica (incluye salas con atencion al menos 3 dias por semana)
Ubicacion: OpenStreetMap por nombre; si no esta, calle o paraje (marcado como aproximado).
"""
import os
import json, re, sys
import numpy as np
import pandas as pd
import geopandas as gpd
import networkx as nx
from scipy.spatial import cKDTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from capas_osm import capas
from config import M, SAL, DATA   # municipio elegido (variable de entorno MUNICIPIO)

OUT = SAL
REFES = f"{DATA}/salud/refes_goya.csv"
OSM = f"{DATA}/salud/osm_salud.json"
RED = f"{DATA}/escuelas/osm_red_vial.json"
EDIF = f"{DATA}/construcciones/goya_edificios2.csv"
SHP22 = f"{DATA}/cartografia/radios2022/radios2022_goya.shp"

# ---------------------------------------------------------------- efectores publicos y su nivel
F = pd.read_csv(REFES, dtype=str)
F = F[F.ORIGEN_FINANCIAMIENTO.isin(["Provincial", "Municipal"])].copy()
F = F[~F.TIPOLOGIA_SIGLA.isin(["ESCL"])]                       # direccion administrativa / sin atencion: fuera
F["nivel"] = np.where(F.TIPOLOGIA_SIGLA == "ESCIG", 1, np.where(F.TIPOLOGIA_SIGLA == "ESSDIT", 2, 3))

osm = [(e["tags"].get("name", "") or "", e.get("center", e)) for e in json.load(open(OSM))["elements"]]
osm = [(n.upper(), c["lat"], c["lon"]) for n, c in osm if "lat" in c and -59.45 < c["lon"] < -58.75]  # sin Reconquista
C = capas()
calles = C["calles"].to_crs(4326)
lug = C["lugares"].to_crs(4326)


def punto_calle(nombre):
    g = calles[calles.nombre.str.contains(nombre, case=False, na=False, regex=False)]
    if not len(g): return None
    p = g.union_all().centroid
    return p.y, p.x


def interseccion(*nombres):
    """Centro de las intersecciones entre las calles nombradas (para un barrio delimitado por calles)."""
    gs = [calles[calles.nombre.str.contains(n, case=False, na=False, regex=False)].union_all() for n in nombres]
    pts = []
    for i in range(len(gs)):
        for j in range(i + 1, len(gs)):
            x = gs[i].intersection(gs[j])
            if not x.is_empty: pts.append(x.centroid)
    if not pts: return None
    return np.mean([p.y for p in pts]), np.mean([p.x for p in pts])


def paraje(nombre):
    g = lug[lug.nombre.str.upper() == nombre.upper()]
    return (g.geometry.y.iloc[0], g.geometry.x.iloc[0]) if len(g) else None


# ubicaciones manuales (cuando OSM no tiene el efector con un nombre reconocible)
MANUAL = {
    "CAPS BELGRANO": ("calle", lambda: punto_calle("S. Rolón y Rubio")),
    "JARDIN": ("barrio Jardin (Ord. 371: Policia Federal, Salta, Pago Largo, Naembe)", lambda: interseccion("Policía Federal", "Salta", "Pago Largo", "Ñaembé")),
    "SAPS RESURRECCION": ("OSM Sala Resureccion", lambda: next(((la, lo) for n, la, lo in osm if "RESURECCION" in n or "RESURRECCION" in n), None)),
    "SALA ASISTENCIA MUNICIPAL": ("calle San Martin (centro)", lambda: (-29.1425, -59.2635)),
    "BUENA VISTA": ("paraje (escuela de Buena Vista)", lambda: (-29.4267, -59.2921)),
    "SAPS SANTA RITA SAN ISIDRO": ("paraje (escuela 866 Santa Rita)", lambda: (-29.7209, -59.4303)),
    "SALA PUERTO BOCA": ("paraje Puerto Boca", lambda: paraje("Puerto Boca")),
    "SAPS TRES BOCAS SAN ISIDRO": ("paraje Puerto Boca", lambda: paraje("Puerto Boca")),
    "SALA APS SAN ISIDRO": ("localidad San Isidro", lambda: paraje("San Isidro")),
    "CIC SAN ISIDRO": ("localidad San Isidro", lambda: paraje("San Isidro")),
    "SAPS STELLA MARIS": ("APROXIMADO: localidad San Isidro", lambda: paraje("San Isidro")),
    "SALA DE PRIMEROS AUXILIOS EL CARMEN": ("paraje El Carmen", lambda: paraje("El Carmen")),
    "CAPS TIA JOSEFINA - COLONIA CAROLINA": ("OSM Carolina", lambda: next(((la, lo) for n, la, lo in osm if "CAROLINA" in n), None)),
    "HOSPITAL REGIONAL DE GOYA PROF. DR. CAMILO MUNIAGURRIA": ("OSM Hospital Zonal", lambda: next(((la, lo) for n, la, lo in osm if "ZONAL" in n), None)),
}
VACIAS = {"SALA", "CAPS", "SAPS", "APS", "BARRIO", "GOYA", "CENTRO", "DE", "LA", "EL", "BO", "Bº", "B"}


def ubicar(nombre):
    if nombre in MANUAL:
        fuente, f = MANUAL[nombre]
        r = f()
        return (r, fuente) if r else (None, "sin ubicar")
    pal = [w for w in re.findall(r"[A-ZÁÉÍÓÚÑ0-9]+", nombre.upper().replace("(GOYA)", "")) if w not in VACIAS and len(w) > 1]
    for n, la, lo in osm:
        nn = n.replace("Á", "A").replace("É", "E").replace("Í", "I").replace("Ó", "O").replace("Ú", "U")
        if pal and all(w.replace("Á", "A").replace("É", "E").replace("Í", "I").replace("Ó", "O").replace("Ú", "U") in nn for w in pal):
            return (la, lo), f"OSM: {n}"
    return None, "sin ubicar"


ub = [ubicar(n) for n in F.ESTABLECIMIENTO_NOMBRE]
F["lat"] = [u[0][0] if u[0] else np.nan for u in ub]
F["lon"] = [u[0][1] if u[0] else np.nan for u in ub]
F["ubicacion"] = [u[1] for u in ub]
print(F[["ESTABLECIMIENTO_NOMBRE", "ORIGEN_FINANCIAMIENTO", "nivel", "ubicacion"]].to_string())
F = F.dropna(subset=["lat"])

# ---------------------------------------------------------------- red vial (igual que escuelas)
el = json.load(open(RED))["elements"]
G = nx.Graph(); coords = {}
for w in el:
    if w.get("type") != "way" or "geometry" not in w: continue
    gs = w["geometry"]; ns = [(round(g["lon"], 7), round(g["lat"], 7)) for g in gs]
    for n, g in zip(ns, gs): coords[n] = (g["lon"], g["lat"])
    for a, b in zip(ns[:-1], ns[1:]): G.add_edge(a, b)
ids = np.empty(len(coords), dtype=object); ids[:] = list(coords)
pts = gpd.GeoSeries(gpd.points_from_xy([coords[i][0] for i in ids], [coords[i][1] for i in ids]), crs=4326).to_crs(22185)
XY = np.c_[pts.x, pts.y]; pos = {n: XY[i] for i, n in enumerate(ids)}
for a, b in G.edges: G[a][b]["w"] = float(np.hypot(*(pos[a] - pos[b])))
comp = max(nx.connected_components(G), key=len); G = G.subgraph(comp).copy()
keep = np.array([n in comp for n in ids]); ids, XY = ids[keep], XY[keep]
arbol = cKDTree(XY)
Fg = gpd.GeoDataFrame(F, geometry=gpd.points_from_xy(F.lon, F.lat), crs=4326).to_crs(22185)
_, ii = arbol.query(np.c_[Fg.geometry.x, Fg.geometry.y]); Fg["nodo"] = ids[ii]
dist = {k: nx.multi_source_dijkstra_path_length(G, set(Fg.loc[Fg.nivel <= k, "nodo"]), weight="w") for k in (1, 2, 3)}

# ---------------------------------------------------------------- casas, radios y poblacion sin cobertura
R = gpd.read_file(SHP22); R = R[R.LINK.astype(str).str.startswith(str(M["dpto"]))].to_crs(22185)
R["radio"] = pd.to_numeric(R.LINK); R = R.dissolve("radio", aggfunc="first").reset_index()[["radio", "TIPO", "geometry"]]
S = gpd.read_file(f"{OUT}/analisis_social.gpkg", layer="radios2022")[["radio", "pob", "sin_cobertura", "solo_plan_estatal"]]
R = R.merge(S, on="radio", how="left")
B = pd.read_csv(EDIF); B = B[B.m2.between(20, 600)]
B = gpd.GeoDataFrame(B, geometry=gpd.points_from_xy(B.lon, B.lat), crs=4326).to_crs(22185)
B = gpd.sjoin(B, R[["radio", "geometry"]], predicate="within").drop(columns="index_right")
acc, ii = arbol.query(np.c_[B.geometry.x, B.geometry.y])
for k in (1, 2, 3):
    B[f"d{k}"] = (np.array([dist[k].get(n, np.nan) for n in ids[ii]]) + acc) / 1000
agg = B.groupby("radio")[["d1", "d2", "d3"]].mean().rename(columns={"d1": "km_hospital", "d2": "km_atencion_diaria", "d3": "km_efector"})
R = R.merge(agg, left_on="radio", right_index=True, how="left")
R["% sin cobertura"] = 100 * R.sin_cobertura / R.pob.replace(0, np.nan)

# tablas: poblacion (y poblacion sin cobertura) segun distancia, repartida entre las casas de cada radio
n = B.groupby("radio").radio.transform("size")
Bb = B.merge(R[["radio", "pob", "sin_cobertura"]], on="radio")
Bb["pob_c"] = Bb.pob / Bb.groupby("radio").radio.transform("size"); Bb["sc_c"] = Bb.sin_cobertura / Bb.groupby("radio").radio.transform("size")
cortes = [-1, 1, 2, 5, 10, 20, 1e9]; et = ["hasta 1 km", "1-2 km", "2-5 km", "5-10 km", "10-20 km", "mas de 20 km"]
filas = []
for k, nom in [(1, "Hospital Regional"), (2, "Atencion diaria con especialidades"), (3, "Cualquier efector publico")]:
    t = Bb.assign(tr=pd.cut(Bb[f"d{k}"], cortes, labels=et)).groupby("tr", observed=False)[["pob_c", "sc_c"]].sum()
    t.columns = ["poblacion", "sin obra social ni plan"]
    t["% de la poblacion"] = 100 * t.poblacion / t.poblacion.sum()
    t["% de los sin cobertura"] = 100 * t["sin obra social ni plan"] / t["sin obra social ni plan"].sum()
    t.insert(0, "nivel", nom); filas.append(t.reset_index())
RES = pd.concat(filas).round(1)
print(RES.to_string(index=False))
# radios prioritarios: muchos sin cobertura y lejos de un centro con atencion diaria
R["prioridad"] = R.sin_cobertura * R.km_atencion_diaria
pri = R.sort_values("prioridad", ascending=False)[["radio", "TIPO", "pob", "sin_cobertura", "% sin cobertura", "km_atencion_diaria", "km_efector", "km_hospital"]].head(15).round(1)
print(pri.to_string(index=False))

R.to_file(f"{OUT}/accesibilidad_salud.gpkg", layer="radios", driver="GPKG")
Fg[["ESTABLECIMIENTO_NOMBRE", "ORIGEN_FINANCIAMIENTO", "TIPOLOGIA_NOMBRE", "nivel", "ubicacion", "geometry"]].to_file(f"{OUT}/accesibilidad_salud.gpkg", layer="efectores", driver="GPKG")
B[["radio", "d1", "d2", "d3", "geometry"]].to_file(f"{OUT}/accesibilidad_salud.gpkg", layer="casas", driver="GPKG")
with pd.ExcelWriter(f"{OUT}/Acceso_salud_publica_Goya.xlsx") as xw:
    RES.to_excel(xw, "Distancias", index=False)
    pri.to_excel(xw, "Radios prioritarios", index=False)
    Fg.drop(columns=["geometry", "nodo"]).to_excel(xw, "Efectores publicos", index=False)
    R.drop(columns="geometry").round(2).to_excel(xw, "Radios", index=False)
print("ok")
