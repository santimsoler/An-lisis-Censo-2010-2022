"""Goya: ¿la RN12 funciona como presa del agua de lluvia que baja desde el este?
Con las fotos ópticas (MNDWI>0.2): agua de más respecto de las fotos secas del mismo satélite, por franjas de distancia
a la ruta, del lado este y del lado oeste, en el tramo que bordea la ciudad. Se sacan las lagunas que ve el radar y el
agua permanente. Lluvia fuerte (40+ mm en 3 días) con río bajo (<4 m) vs. lluvia con río alto.
"""
import io, json, zipfile, numpy as np, pandas as pd, geopandas as gpd, rasterio.features
from rasterio.transform import Affine, rowcol
from shapely.geometry import LineString, box
from shapely.ops import unary_union
from scipy.ndimage import distance_transform_edt
S = "salidas/provincias/18/inundaciones"
zo = zipfile.ZipFile("data/provincias/18/inundaciones/optico_goya.zip"); O = "optico_goya/"
go = json.loads(zo.read(O + "grilla.json")); To = Affine(*go["transform"]); H, W = go["alto"], go["ancho"]; EP = go["epsg"]

# RN12 en la zona de Goya
els = json.load(open("data/provincias/18/osm/osm_red_vial_provincia.json")); els = els.get("elements", els) if isinstance(els, dict) else els
lin = [LineString([(p["lon"], p["lat"]) for p in e["geometry"]]) for e in els
       if "RN12" in str(e.get("tags", {}).get("ref", "")).split(";") and e.get("geometry")]
ruta = gpd.GeoSeries(lin, crs=4326).to_crs(EP)
x0, y1 = To * (0, 0); x1, y0 = To * (W, H)
ruta = unary_union(ruta[ruta.intersects(box(x0, y0, x1, y1))].tolist())
# distancia con signo a la ruta: + este, - oeste
mr = rasterio.features.rasterize([(ruta.buffer(15), 1)], out_shape=(H, W), transform=To, fill=0, dtype="uint8") > 0
d = distance_transform_edt(~mr) * 10
cc, rr = np.meshgrid(np.arange(W), np.arange(H)); xs, ys = To * (cc + 0.5, rr + 0.5)
# lado: para cada fila, x de la ruta en esa fila (la ruta corre más o menos norte-sur junto a Goya)
xr = np.full(H, np.nan)
for i in range(H):
    j = np.where(mr[i])[0]
    if len(j): xr[i] = xs[i, j].mean()
xr = pd.Series(xr).interpolate(limit_direction="both").values
lado = np.where(xs > xr[:, None], 1, -1)
sd = d * lado
# solo el tramo que bordea la ciudad: radios urbanos 2022 de Goya + 2 km
import sys; sys.path.insert(0, "src")
R = gpd.read_file("data/provincias/18/cartografia/radios2022_ctes.shp").to_crs(EP)
import os; os.environ["AREA"] = "18070020"; import areas
urb = R[pd.to_numeric(R.LINK, errors="coerce").isin(areas.radios_2022())].union_all()
zona = rasterio.features.rasterize([(urb.buffer(2000), 1)], out_shape=(H, W), transform=To, fill=0, dtype="uint8") > 0
filas_ok = np.where(mr.any(1) & zona.any(1))[0]
tramo = np.zeros((H, W), bool); tramo[filas_ok.min():filas_ok.max() + 1] = True
# lagunas (radar) y agua permanente: se excluyen
zr = zipfile.ZipFile("data/provincias/18/inundaciones/inundaciones_goya.zip"); Rr = "inundaciones_goya/"
gr = json.loads(zr.read(Rr + "grilla.json")); Tr = Affine(*gr["transform"]); acc = cnt = None
for f in [x for x in zr.namelist() if x.endswith(".npz")][::2]:
    m = np.load(io.BytesIO(zr.read(f)))["m"]
    if acc is None: acc = np.zeros(m.shape, "uint16"); cnt = np.zeros(m.shape, "uint16")
    if m.shape != acc.shape: continue
    v = m != 128; acc += ((m & 1) > 0) & v; cnt += v
frR = acc / np.maximum(cnt, 1)
r2, c2 = rowcol(Tr, xs.ravel(), ys.ravel()); r2 = np.clip(np.array(r2), 0, frR.shape[0] - 1); c2 = np.clip(np.array(c2), 0, frR.shape[1] - 1)
lag = (frR[r2, c2] >= 0.2).reshape(H, W)
F = pd.read_csv(f"{S}/goya_optico_fotos.csv"); F = F[~F.descartada].copy()
F["anio"] = F.dia.str[:4].astype(int)
BANDAS = [(-2000, -1000), (-1000, -500), (-500, -200), (-200, 0), (0, 200), (200, 500), (500, 1000), (1000, 2000)]
base = zona & tramo & ~lag & ~mr
mb = {b: base & (sd > b[0]) & (sd <= b[1]) for b in BANDAS}
def frac(m):
    v = m != 128; w = ((m & 2) > 0) & v
    return {b: (w & mb[b]).sum() / max((v & mb[b]).sum(), 1) for b in BANDAS}
filas = []
for _, r in F.iterrows():
    m = np.load(io.BytesIO(zo.read(O + "img/" + r.archivo)))["m"]
    filas.append({"dia": r.dia, "familia": r.familia, "anio": r.anio, "lluvia_3d": r.lluvia_3d, "lluvia_7d": r.lluvia_7d, "seco_base": r.seco_base,
                  **{f"{b[0]}_{b[1]}": v for b, v in frac(m).items()}})
X = pd.DataFrame(filas); cols = [f"{b[0]}_{b[1]}" for b in BANDAS]
# río (media diaria del Paraná en Goya) y lluvia
leer = lambda n: zo.read(O + n)
rio = None
for n in ["rio_23_desde1960.csv", "rio_26265_desde1960.csv", "rio_6844_desde1960.csv"]:
    x = pd.read_csv(io.BytesIO(leer(n)), header=None)
    x["dia"] = pd.to_datetime(x[0], utc=True, errors="coerce").dt.tz_convert("America/Argentina/Buenos_Aires").dt.date.astype(str)
    s = pd.to_numeric(x[x.columns[-2]], errors="coerce").groupby(x.dia).mean(); s = s[(s > -5) & (s < 20)]
    rio = s if rio is None else rio.combine_first(s)
X["rio"] = X.dia.map(rio)
sec = X[X.lluvia_7d < 5]
seco = X[X.seco_base.astype(bool)]
def exceso(r):
    s = seco[(seco.familia == r.familia) & ((seco.anio - r.anio).abs() <= 4)]
    return pd.Series({c: 100 * (r[c] - s[c].mean()) for c in cols})
E = pd.concat([X[["dia", "lluvia_3d", "rio"]], X.apply(exceso, axis=1)], axis=1)
E.to_csv(f"{S}/goya_ruta12_franjas.csv", index=False)
nombres = {c: ("oeste " if c.startswith("-") else "este ") + c.replace("-", "").replace("_", "-") + " m" for c in cols}
out = {}
for k, q in {"lluvia 40+ mm, río <4 m": (E.lluvia_3d >= 40) & (E.rio < 4),
             "lluvia 40+ mm, río 4+ m": (E.lluvia_3d >= 40) & (E.rio >= 4),
             "sin lluvia, río 5+ m": (E.lluvia_3d < 5) & (E.rio >= 5)}.items():
    out[k] = E.loc[q, cols].mean().rename(nombres).round(2); out[k]["n fotos"] = int(q.sum())
T = pd.DataFrame(out); T.to_csv(f"{S}/goya_ruta12_presa.csv")
print(T.to_string())
q = (E.lluvia_3d >= 40)
print("\nfotos con lluvia 40+: este 0-500 m vs oeste 0-500 m (pts de agua de más)")
E["este"] = E[["0_200", "200_500"]].mean(1); E["oeste"] = E[["-200_0", "-500_-200"]].mean(1)
print(E.loc[q, ["dia", "lluvia_3d", "rio", "este", "oeste"]].round(2).to_string(index=False))
