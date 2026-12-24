"""Goya: zonas que se anegan según vecinos (aproximadas con calles de OSM) y lo que ve el radar en cada una.

Zonas (aproximación geométrica, a confirmar):
  1. Los Chacales y Villa Orestina: al este de la ruta 12.
  2. Francisco I y Matadero: al sur de la avenida Neustadt (hasta 1,2 km), al oeste de la ruta 12.
  3. Esperanza e Itatí: al norte de la avenida Neustadt (hasta 1 km), al oeste de la ruta 12.
  4. Puerto Boca: 700 m alrededor del caserío (se anega con la creciente).
Por pasada: % de la zona con agua (detección principal y sensible) fuera del agua permanente, y exceso por lluvia
frente a pasadas secas del mismo satélite con el río a menos de 0,4 m.
"""
import sys as _s, os as _o; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__)))
import io, json, zipfile, warnings
import numpy as np, pandas as pd, geopandas as gpd
import rasterio.features
from rasterio.transform import Affine
from shapely.geometry import LineString, Point
from shapely.ops import unary_union, split
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
warnings.filterwarnings("ignore")
import areas

S = "salidas/provincias/18/inundaciones"
Z = zipfile.ZipFile("data/provincias/18/inundaciones/inundaciones_goya.zip"); RAIZ = "inundaciones_goya/"
leer = lambda n: Z.read(RAIZ + n)
grid = json.loads(leer("grilla.json")); T = Affine(*grid["transform"]); W, H = grid["ancho"], grid["alto"]; EPSG = grid["epsg"]

# ---------------------------------------------------------------- zonas
areas.AREA = 18070020
G = gpd.read_file("data/provincias/18/cartografia/radios2022_ctes.shp")
G["radio"] = pd.to_numeric(G.LINK, errors="coerce")
G = G[G.radio.isin(areas.radios_2022())].to_crs(22185)
urb = unary_union(G.geometry).buffer(300)
E = json.load(open("data/goya/osm/osm_calles_ciudad.json"))["elements"] + json.load(open("data/goya/osm/osm_rutas_dpto.json"))["elements"]
lin = lambda f: gpd.GeoSeries([LineString([(p["lon"], p["lat"]) for p in e["geometry"]]) for e in E if "geometry" in e and f(e.get("tags", {}))],
                              crs=4326).to_crs(22185)
neu = unary_union(lin(lambda t: t.get("name") == "Avenida Neustad"))
rn12 = unary_union(lin(lambda t: "RN12" in str(t.get("ref", ""))))
# lado de una línea: se extiende la línea y se usa un polígono grande de cada lado
def lado(linea, punto_ref, largo=20000):
    x0, y0, x1, y1 = linea.bounds
    c = linea.centroid
    if (x1 - x0) > (y1 - y0):       # línea este-oeste: norte / sur
        y = np.interp(punto_ref.x, *zip(*sorted(set((round(px), py) for px, py in
                        [pt for g in getattr(linea, "geoms", [linea]) for pt in g.coords]))))
        return "norte" if punto_ref.y > y else "sur"
    return None
# Neustadt: se toma como recta media (en Goya va casi este-oeste) y se extiende 800 m al oeste
xs, ys = zip(*[pt for g in getattr(neu, "geoms", [neu]) for pt in g.coords])
k = np.polyfit(xs, ys, 1); xa, xb = min(xs) - 800, max(xs) + 200
neu_recta = LineString([(xa, k[0] * xa + k[1]), (xb, k[0] * xb + k[1])])
rx, ry = zip(*[pt for g in getattr(rn12, "geoms", [rn12]) for pt in g.coords])
cerca = [(x, y) for x, y in zip(rx, ry) if neu_recta.distance(Point(x, y)) < 6000]
cx, cy = zip(*cerca); k2 = np.polyfit(cy, cx, 1)                 # ruta 12 cerca de la ciudad: x en función de y
y_lo, y_hi = min(cy) - 3000, max(cy) + 3000
oeste_ruta = lambda p: p.x < k2[0] * p.y + k2[1]
caja = gpd.GeoSeries([urb.buffer(1500)], crs=22185).iloc[0]
celdas = []
def franja(dist, norte):
    b = neu_recta.buffer(dist, cap_style=2)
    pts = b.exterior.coords
    return b
sur = neu_recta.buffer(1200, single_sided=True) if False else None
# polígonos por lado usando offsets
off_n = neu_recta.parallel_offset(1000, "left"); off_s = neu_recta.parallel_offset(1200, "right")
from shapely.geometry import Polygon
def entre(a, b): return Polygon(list(a.coords) + list(b.coords)[::-1]).buffer(0)
pn, ps = entre(neu_recta, off_n), entre(neu_recta, off_s)
if pn.centroid.y < ps.centroid.y: pn, ps = ps, pn
ruta_linea = LineString([(k2[0] * y + k2[1], y) for y in (y_lo, y_hi)])
este = Polygon([(k2[0] * y_lo + k2[1], y_lo), (k2[0] * y_hi + k2[1], y_hi), (k2[0] * y_hi + k2[1] + 4000, y_hi), (k2[0] * y_lo + k2[1] + 4000, y_lo)])
oeste = Polygon([(k2[0] * y_lo + k2[1], y_lo), (k2[0] * y_hi + k2[1], y_hi), (k2[0] * y_hi + k2[1] - 9000, y_hi), (k2[0] * y_lo + k2[1] - 9000, y_lo)])
pb = gpd.GeoSeries([Point(-59.3351789, -29.1675464)], crs=4326).to_crs(22185).iloc[0]
ZONAS = gpd.GeoDataFrame({"zona": ["Los Chacales y Villa Orestina (este de la ruta 12)",
                                   "Francisco I y Matadero (sur de av. Neustadt)",
                                   "Esperanza e Itati (norte de av. Neustadt)",
                                   "Puerto Boca (creciente)"],
                          "geometry": [este.intersection(urb), ps.intersection(oeste).intersection(urb),
                                       pn.intersection(oeste).intersection(urb), pb.buffer(700)]}, crs=22185)
ZONAS["km2"] = (ZONAS.area / 1e6).round(2)
ZONAS.to_file(f"{S}/goya_zonas_vecinos.gpkg", driver="GPKG")
print(ZONAS[["zona", "km2"]].to_string(index=False))

# mapa para confirmar las zonas
fig, ax = plt.subplots(figsize=(7, 7))
G.to_crs(22185).boundary.plot(ax=ax, color="#999", lw=0.3)
gpd.GeoSeries([neu], crs=22185).plot(ax=ax, color="k", lw=2)
gpd.GeoSeries([rn12], crs=22185).clip(caja).plot(ax=ax, color="#c00", lw=2)
cols = ["#1f78b4", "#ff7f00", "#33a02c", "#6a3d9a"]
for (_, z), c in zip(ZONAS.iterrows(), cols):
    gpd.GeoSeries([z.geometry], crs=22185).plot(ax=ax, color=c, alpha=0.45)
    p = z.geometry.representative_point(); ax.annotate(z.zona.split(" (")[0], (p.x, p.y), fontsize=8, ha="center", weight="bold")
ax.annotate("Av. Neustadt", (neu.centroid.x, neu.centroid.y + 80), fontsize=7)
ax.annotate("Ruta 12", (k2[0] * (neu.centroid.y + 1500) + k2[1] + 100, neu.centroid.y + 1500), fontsize=7, color="#c00")
b = urb.buffer(800).bounds; ax.set_xlim(b[0], b[2]); ax.set_ylim(b[1], b[3]); ax.set_axis_off()
ax.set_title("Goya: zonas que se anegan (aproximadas). ¿Están bien ubicadas?", fontsize=10)
fig.savefig(f"{S}/goya_zonas_vecinos.png", dpi=150, bbox_inches="tight")

# ---------------------------------------------------------------- radar por zona
ZG = ZONAS.to_crs(EPSG)
RZ = rasterio.features.rasterize(zip(ZG.geometry, range(1, 5)), out_shape=(H, W), transform=T, fill=0, dtype="int16")
M0 = pd.read_csv(io.BytesIO(leer("s1_pasadas.csv"))).drop_duplicates("archivo", keep="last")
nombres = set(n[len(RAIZ) + 3:] for n in Z.namelist() if n.startswith(RAIZ + "s1/"))
M0 = M0[M0.archivo.isin(nombres)]; M0["pasada"] = M0.fecha.str[:16] + "_" + M0.orbita_relativa.astype(str)
def mosaico(archivos):
    out = None
    for f in archivos:
        m = np.load(io.BytesIO(leer("s1/" + f)))["m"]
        if out is None: out = m.copy()
        else: h = out == 128; out[h] = m[h]
    return out
P = M0.groupby("pasada").agg(fecha=("fecha", "first"), plataforma=("plataforma", "first"), archivos=("archivo", list)).reset_index()
zon = RZ > 0
keep, mos = [], {}
for i, r in P.iterrows():
    m = mosaico(r.archivos)
    if (m[zon] != 128).mean() > 0.98: keep.append(i)
P = P.loc[keep].reset_index(drop=True)
P["grupo"] = P.plataforma.str.upper().str[-2:].replace({"1D": "1C", "1A": "1B"})
FG, FS = {}, {}
for gs, q in P.groupby("grupo"):
    c2 = np.zeros((H, W), "uint16"); c1 = np.zeros((H, W), "uint16")
    for a in q.archivos:
        m = mosaico(a); c2 += (m & 2) > 0; c1 += (m & 1) > 0
    FG[gs], FS[gs] = c2 / len(q), c1 / len(q)
perm = sum((FG[g] * (P.grupo == g).sum()) for g in FG) / len(P) > 0.40
filas = []
for _, r in P.iterrows():
    m = mosaico(r.archivos)
    a2 = ((m & 2) > 0) & (FG[r.grupo] < 0.10) & ~perm
    a1 = ((m & 1) > 0) & (FS[r.grupo] < 0.05) & ~perm
    d = {"fecha": r.fecha, "grupo": r.grupo}
    for z in range(1, 5):
        sel = (RZ == z) & ~perm
        d[f"z{z}_principal"] = 100 * a2[sel].mean(); d[f"z{z}_sensible"] = 100 * a1[sel].mean()
    filas.append(d)
ZP = pd.DataFrame(filas)
ZP["dia"] = pd.to_datetime(ZP.fecha).dt.tz_convert("America/Argentina/Buenos_Aires").dt.date.astype(str)
MP = pd.read_csv(f"{S}/goya_pasadas.csv")[["dia", "rio_m", "previa_1d", "previa_2d", "previa_7d", "carga_30d"]].drop_duplicates("dia")
ZP = ZP.merge(MP, on="dia", how="left")
ZP.to_csv(f"{S}/goya_zonas_vecinos_por_pasada.csv", index=False)
print("pasadas que cubren las cuatro zonas:", len(ZP))

seco = ZP[ZP.previa_7d < 5]
out = []
for _, r in ZP[(ZP.previa_2d >= 20) | (ZP.rio_m >= 5)].iterrows():
    base = seco[(seco.grupo == r.grupo) & ((seco.rio_m - r.rio_m).abs() <= 0.4)]
    if len(base) < 2: continue
    d = {"dia": r.dia, "rio_m": r.rio_m, "lluvia_2d": r.previa_2d, "carga_30d": r.carga_30d}
    for z in range(1, 5):
        d[f"z{z}"] = round(r[f"z{z}_sensible"] - base[f"z{z}_sensible"].median(), 2)
    out.append(d)
EX = pd.DataFrame(out).sort_values("dia")
EX.to_csv(f"{S}/goya_zonas_vecinos_exceso.csv", index=False)
print("\nexceso de superficie con agua (puntos %, detección sensible) frente a días secos con el mismo río:")
print(EX.to_string(index=False))
for z in range(1, 5):
    print(ZONAS.zona[z - 1], "| media río<4 y lluvia:", round(EX[(EX.rio_m < 4) & (EX.lluvia_2d >= 20)][f"z{z}"].mean(), 2),
          "| río>=4 y lluvia:", round(EX[(EX.rio_m >= 4) & (EX.lluvia_2d >= 20)][f"z{z}"].mean(), 2),
          "| río>=5 sin lluvia:", round(EX[(EX.rio_m >= 5) & (EX.lluvia_2d < 20)][f"z{z}"].mean(), 2))
