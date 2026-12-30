"""Goya: barrios que se anegan según vecinos, ubicados con los barrios de OpenStreetMap, y lo que muestran las fotos
ópticas (1986-2026) en cada uno, según lluvia y altura del río.

Cada barrio de OSM viene como punto: se arma su zona con la celda de Voronoi entre todos los barrios con nombre de Goya,
recortada a 500 m del punto y al área urbana. Los Chacales no figura en OSM.
Por foto y barrio: % de la superficie (fuera de agua permanente) con agua clara (MNDWI > 0,2) en un píxel que en fotos
secas de ese satélite casi nunca tiene agua; exceso frente a la base seca del mismo satélite en años cercanos (±4).
"""
import sys as _s, os as _o; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__)))
import io, json, zipfile, warnings
import numpy as np, pandas as pd, geopandas as gpd
import rasterio.features
from rasterio.transform import Affine
from shapely.geometry import Point, MultiPoint
from shapely.ops import voronoi_diagram, unary_union
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
warnings.filterwarnings("ignore")
import areas

S = "salidas/provincias/18/inundaciones"
import sys
TODOS = len(sys.argv) > 1 and sys.argv[1] == "todos"     # todos los barrios con nombre de la ciudad
OBJ = {"Barrio Villa Orestina": "Villa Orestina", "Barrio Francisco I": "Francisco I", "Barrio Matadero": "Matadero",
       "Barrio Esperanza": "Esperanza", "Barrio Virgen de Itatí": "Itatí", "Puerto Boca": "Puerto Boca"}
SUF = "_todos" if TODOS else ""

# ---------------------------------------------------------------- zonas de barrios
areas.AREA = 18070020
G = gpd.read_file("data/provincias/18/cartografia/radios2022_ctes.shp")
G["radio"] = pd.to_numeric(G.LINK, errors="coerce")
G = G[G.radio.isin(areas.radios_2022())].to_crs(22185)
urb = unary_union(G.geometry).buffer(200)
E = json.load(open("data/provincias/18/barrios/osm_barrios_18070.json"))["elements"]
P = pd.DataFrame([{"nombre": e["tags"].get("name"), "lon": e["lon"], "lat": e["lat"]} for e in E
                  if e["type"] == "node" and e.get("tags", {}).get("name") and not e["tags"]["name"].lower().startswith(("mz", "mx"))])
P = gpd.GeoDataFrame(P, geometry=gpd.points_from_xy(P.lon, P.lat), crs=4326).to_crs(22185).drop_duplicates("nombre")
P = P[P.distance(urb) < 1500]
P = P[~P.nombre.str.startswith(("Comisar", "Colonia", "Paraje", "Puesto", "Paso ", "Rincón"))]
if TODOS:
    dentro = P[P.distance(urb) < 1].nombre
    OBJ = {n: n.replace("Barrio ", "") for n in dentro}
    OBJ["Puerto Boca"] = "Puerto Boca"
vor = voronoi_diagram(MultiPoint(list(P.geometry)), envelope=urb.buffer(3000))
celdas = []
for nom, corto in OBJ.items():
    q = P[P.nombre == nom]
    if not len(q): print("no está en OSM:", nom); continue
    p = q.geometry.iloc[0]
    c = [g for g in vor.geoms if g.contains(p)][0]
    geo = c.intersection(p.buffer(600 if TODOS else 500))
    if corto != "Puerto Boca": geo = geo.intersection(urb)
    celdas.append({"barrio": corto, "geometry": geo})
# Los Chacales: asentamiento lindero a las ex vías del FC Urquiza, al este de la ruta 12 (dato de vecinos; no está en OSM).
from shapely.geometry import LineString
VIAS = json.load(open("data/provincias/18/osm_vias/vias_goya.json"))["elements"]
via = gpd.GeoSeries([LineString([(q["lon"], q["lat"]) for q in e["geometry"]]) for e in VIAS], crs=4326).to_crs(22185)
via = unary_union(list(via))
ruta = gpd.GeoSeries([LineString([(q["lon"], q["lat"]) for q in e["geometry"]]) for e in
                      json.load(open("data/goya/osm/osm_rutas_dpto.json"))["elements"]
                      if "geometry" in e and "RN12" in str(e.get("tags", {}).get("ref", ""))], crs=4326).to_crs(22185)
cruce = via.intersection(unary_union(list(ruta)))
pc = cruce if cruce.geom_type == "Point" else (list(cruce.geoms)[0] if hasattr(cruce, "geoms") and len(cruce.geoms) else None)
if pc is not None:
    este = via.intersection(pc.buffer(1500))
    chac = este.buffer(120).difference(gpd.GeoSeries([pc], crs=22185).buffer(150).iloc[0])
    # solo el lado este de la ruta
    chac = gpd.GeoSeries([chac], crs=22185).explode(index_parts=False)
    chac = chac[chac.centroid.x > pc.x].union_all() if len(chac) else None
    if chac is not None and not chac.is_empty:
        celdas.append({"barrio": "Los Chacales", "geometry": chac})
        print(f"Los Chacales: franja de 120 m a cada lado de las ex vías, hasta 1,5 km al este de la ruta 12")
Z = gpd.GeoDataFrame(celdas, crs=22185); Z["km2"] = (Z.area / 1e6).round(2)
Z.to_file(f"{S}/goya_barrios_vecinos{SUF}.gpkg", driver="GPKG")
print(Z[["barrio", "km2"]].to_string(index=False))

fig, ax = plt.subplots(figsize=(7, 7))
G.boundary.plot(ax=ax, color="#bbb", lw=0.3)
cols = ["#1f78b4", "#ff7f00", "#e31a1c", "#33a02c", "#6a3d9a", "#b15928"]
if not TODOS:
  for (_, z), c in zip(Z.iterrows(), cols):
    gpd.GeoSeries([z.geometry], crs=22185).plot(ax=ax, color=c, alpha=0.5)
    p = z.geometry.representative_point(); ax.annotate(z.barrio, (p.x, p.y), fontsize=8, ha="center", weight="bold")
P.plot(ax=ax, color="k", markersize=2)
b = urb.buffer(1500).bounds; ax.set_xlim(b[0], b[2]); ax.set_ylim(b[1], b[3]); ax.set_axis_off()
ax.set_title("Goya: barrios que se anegan (zona de cada barrio de OpenStreetMap)", fontsize=10)
fig.savefig(f"{S}/goya_barrios_vecinos{SUF}.png", dpi=150, bbox_inches="tight")

# ---------------------------------------------------------------- fotos ópticas por barrio
ZP = zipfile.ZipFile("data/provincias/18/inundaciones/optico_goya.zip"); RAIZ = "optico_goya/"
leer = lambda n: ZP.read(RAIZ + n)
grid = json.loads(leer("grilla.json")); T = Affine(*grid["transform"]); W, H = grid["ancho"], grid["alto"]
RZ = rasterio.features.rasterize(zip(Z.to_crs(grid["epsg"]).geometry, range(1, len(Z) + 1)), out_shape=(H, W), transform=T, fill=0, dtype="int16")
F = pd.read_csv(f"{S}/goya_optico_fotos.csv")
F = F[~F.descartada].copy(); F["anio"] = F.dia.str[:4].astype(int)
F["sat"] = F.satelite.str.replace(r"Sentinel-2.", "Sentinel-2", regex=True)
cargar = lambda f: np.load(io.BytesIO(leer("img/" + f)))["m"]
seco = F.seco_base.astype(bool)
FREQ, cnt = {}, {}
for fam, q in F[seco].groupby("familia"):
    a = np.zeros((H, W), "uint16"); v = np.zeros((H, W), "uint16")
    for f in q.archivo:
        m = cargar(f); vv = m != 128; v += vv; a += ((m & 2) > 0) & vv
    FREQ[fam] = a / np.maximum(v, 1); cnt[fam] = v
tot = sum(FREQ[k] * cnt[k] for k in FREQ) / np.maximum(sum(cnt.values()), 1)
perm = tot > 0.40
filas = []
for _, r in F.iterrows():
    m = cargar(r.archivo); v = m != 128
    a = ((m & 2) > 0) & (FREQ[r.familia] < 0.10) & v & ~perm
    d = {"dia": r.dia, "sat": r.sat, "anio": r.anio}
    for k, b in enumerate(Z.barrio, 1):
        sel = (RZ == k) & ~perm
        vis = (v & sel).sum()
        d[b] = 100 * (a & sel).sum() / vis if vis >= 0.6 * sel.sum() else np.nan
    filas.append(d)
X = pd.DataFrame(filas)
# río (media diaria del Paraná en Goya) y lluvia
rio = None
for n in ["rio_23_desde1960.csv", "rio_26265_desde1960.csv", "rio_6844_desde1960.csv"]:
    x = pd.read_csv(io.BytesIO(leer(n)), header=None)
    x["dia"] = pd.to_datetime(x[0], utc=True, errors="coerce").dt.tz_convert("America/Argentina/Buenos_Aires").dt.date.astype(str)
    s = pd.to_numeric(x[x.columns[-2]], errors="coerce").groupby(x.dia).mean(); s = s[(s > -5) & (s < 20)]
    rio = s if rio is None else rio.combine_first(s)
X = X.merge(F[["dia", "lluvia_3d", "lluvia_7d", "carga_30d", "seco_base"]], on="dia")
X["rio_m"] = X.dia.map(rio)
sec = X[X.seco_base.astype(bool)]
for b in Z.barrio:
    def base(r):
        q = sec[(sec.sat == r.sat) & ((sec.anio - r.anio).abs() <= 4)][b].dropna()
        return q.median() if len(q) >= 3 else np.nan
    X[f"{b}_exceso"] = X[b] - X.apply(base, axis=1)
X.to_csv(f"{S}/goya_barrios_vecinos{SUF}_optico.csv", index=False)
print("\nfotos con río:", int(X.rio_m.notna().sum()), "de", len(X))

esc = {"lluvia 40 mm+, río bajo (<4 m)": (X.lluvia_3d >= 40) & (X.rio_m < 4),
       "lluvia 40 mm+, río alto (4 m+)": (X.lluvia_3d >= 40) & (X.rio_m >= 4),
       "lluvia 20-40 mm, río alto (4 m+)": X.lluvia_3d.between(20, 40, inclusive="left") & (X.rio_m >= 4),
       "sin lluvia, río muy alto (5 m+)": (X.lluvia_7d < 5) & (X.rio_m >= 5)}
tab = pd.DataFrame({k: X[m][[f"{b}_exceso" for b in Z.barrio]].mean().values for k, m in esc.items()}, index=Z.barrio).round(2)
n = {k: int(m.sum()) for k, m in esc.items()}
tab.columns = [f"{k} (n={n[k]})" for k in tab.columns]
tab.to_csv(f"{S}/goya_barrios_vecinos{SUF}_escenarios.csv")
print("\nexceso medio de superficie con agua (puntos %) por barrio y escenario:"); print(tab.to_string())
fuerte = X[(X.lluvia_3d >= 40) | (X.rio_m >= 5)].sort_values("dia")
cols_ex = [f"{b}_exceso" for b in Z.barrio]
print("\nfotos con lluvia fuerte o río muy alto:")
print(fuerte[["dia", "sat", "lluvia_3d", "rio_m"] + cols_ex].round(2).rename(columns=lambda c: c.replace("_exceso", "")).to_string(index=False))

# ---------------------------------------------------------------- resumen por barrio
L = X[X.lluvia_3d >= 40]
res = []
for b in Z.barrio:
    e = L[f"{b}_exceso"]
    res.append({"barrio": b, "fotos_lluvia_40mm": int(e.notna().sum()), "con_agua_1pto": int((e >= 1).sum()),
                "pct_fotos_con_agua": round(100 * (e >= 1).mean(), 1) if e.notna().any() else np.nan,
                "fechas": ", ".join(L.loc[e >= 1, "dia"]),
                "exceso_lluvia_rio_bajo": round(X[(X.lluvia_3d >= 40) & (X.rio_m < 4)][f"{b}_exceso"].mean(), 2),
                "exceso_lluvia_rio_alto": round(X[(X.lluvia_3d >= 20) & (X.rio_m >= 4)][f"{b}_exceso"].mean(), 2),
                "exceso_creciente_sin_lluvia": round(X[(X.lluvia_7d < 5) & (X.rio_m >= 5)][f"{b}_exceso"].mean(), 2)})
RES = pd.DataFrame(res).sort_values(["con_agua_1pto", "exceso_lluvia_rio_bajo"], ascending=False)
RES.to_csv(f"{S}/goya_barrios_resumen{SUF}.csv", index=False)
print(RES.drop(columns="fechas").head(40).to_string(index=False))
if TODOS:
    Z2 = Z.merge(RES, on="barrio")
    fig, axs = plt.subplots(1, 2, figsize=(13, 7))
    for ax, col, tit in [(axs[0], "con_agua_1pto", "Fotos con agua después de lluvias de 40 mm o más"),
                         (axs[1], "exceso_creciente_sin_lluvia", "Agua extra con creciente (río 5 m o más, sin lluvia), puntos %")]:
        G.boundary.plot(ax=ax, color="#ccc", lw=0.3)
        Z2.plot(ax=ax, column=col, cmap="YlOrRd", legend=True, edgecolor="#666", lw=0.3,
                legend_kwds={"shrink": 0.6}, vmin=0)
        for _, z in Z2[Z2[col] >= (2 if col == "con_agua_1pto" else 1)].iterrows():
            p = z.geometry.representative_point(); ax.annotate(z.barrio, (p.x, p.y), fontsize=6, ha="center")
        b = urb.buffer(1500).bounds; ax.set_xlim(b[0], b[2]); ax.set_ylim(b[1], b[3]); ax.set_axis_off(); ax.set_title(tit, fontsize=10)
    fig.suptitle("Goya: barrios que se anegan según las fotos ópticas Landsat y Sentinel-2 (1986-2026)", fontsize=11)
    fig.savefig(f"{S}/goya_barrios_mapa_anegamiento.png", dpi=150, bbox_inches="tight")
