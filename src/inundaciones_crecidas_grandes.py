"""Goya: crecidas grandes con todas las escenas Landsat (celda 14), incluido MSS 1982-83.
Índice de agua por foto (MNDWI en TM/OLI, NDWI verde-infrarrojo cercano en MSS). El umbral de agua se fija en cada foto
con el método de Otsu entre el Paraná (agua segura) y el campo, porque MSS viene en números digitales sin calibrar.
Por barrio: % con agua en la foto menos el % en las fotos secas de referencia del mismo sensor.
"""
import io, json, zipfile, glob
import numpy as np, pandas as pd, geopandas as gpd, rasterio.features
from rasterio.transform import Affine
D = "data/provincias/18/inundaciones/crecidas/crecidas_goya"; S = "salidas/provincias/18/inundaciones"
g = json.load(open(f"{D}/grilla.json")); T = Affine(*g["transform"]); W, H = g["ancho"], g["alto"]; EP = g["epsg"]
M = pd.read_csv(f"{D}/fotos.csv"); M = M[M.archivo.notna()].copy(); M["dia"] = M.fecha.str[:10]
zo = zipfile.ZipFile("data/provincias/18/inundaciones/optico_goya.zip"); O = "optico_goya/"
rio = None
for n in ["rio_23_desde1960.csv", "rio_26265_desde1960.csv", "rio_6844_desde1960.csv"]:
    x = pd.read_csv(io.BytesIO(zo.read(O + n)), header=None)
    x["dia"] = pd.to_datetime(x[0], utc=True, errors="coerce").dt.tz_convert("America/Argentina/Buenos_Aires").dt.date.astype(str)
    s = pd.to_numeric(x[x.columns[-2]], errors="coerce").groupby(x.dia).mean(); s = s[(s > -5) & (s < 20)]
    rio = s if rio is None else rio.combine_first(s)
M["rio_m"] = M.dia.map(rio).round(2)


def otsu(v):
    h, b = np.histogram(v, bins=100, range=(-1, 1)); c = (b[:-1] + b[1:]) / 2; w = h.cumsum(); mu = (h * c).cumsum()
    wt, mt = w[-1], mu[-1]; with_ = (w > 0) & (w < wt)
    var = np.where(with_, (mt * w - mu * wt) ** 2 / np.maximum(w * (wt - w), 1), 0)
    return c[int(np.argmax(var))]


agua, thr = {}, {}
for r in M.itertuples():
    i = np.load(f"{D}/img/{r.archivo}")["i"].astype("float32"); ok = i != -128; v = i[ok] / 100
    t = otsu(v); thr[r.archivo] = t
    a = np.where(ok, i / 100 > t, np.nan); agua[r.archivo] = a
M["umbral"] = M.archivo.map(thr).round(2)
Z = gpd.read_file(f"{S}/goya_barrios_vecinos_todos.gpkg")
Z = pd.concat([Z[Z.barrio != "Los Chacales"], gpd.read_file(f"{S}/goya_barrios_vecinos.gpkg").query("barrio == 'Los Chacales'")]).to_crs(EP).reset_index(drop=True)
masks = {b: rasterio.features.rasterize([(geo, 1)], out_shape=(H, W), transform=T, fill=0, dtype="uint8") > 0 for b, geo in zip(Z.barrio, Z.geometry)}
filas = []
for r in M.itertuples():
    a = agua[r.archivo]; f = {"dia": r.dia, "sensor": r.sensor, "satelite": r.satelite, "crecida": r.crecida, "tipo": r.tipo, "rio_m": r.rio_m}
    for b, m in masks.items():
        x = a[m]; ok = np.isfinite(x)
        f[b] = 100 * np.nanmean(x) if ok.mean() >= 0.6 else np.nan
    filas.append(f)
X = pd.DataFrame(filas)
B = list(masks)
out = []
for (c, sen), q in X.groupby(["crecida", "sensor"]):
    ref = q[q.tipo == "referencia seca"][B].median()
    ev = q[q.tipo == "crecida"].copy()
    ev[B] = ev[B] - ref
    out.append(ev)
E = pd.concat(out).sort_values("dia"); E.to_csv(f"{S}/goya_crecidas_grandes_barrios.csv", index=False)
M.to_csv(f"{S}/goya_crecidas_grandes_fotos.csv", index=False)
pd.set_option("display.width", 250)
cols = ["Puerto Boca", "Puerto Goya", "Santa Catalina", "Bartolomé Mitre", "Remanso", "Costa de las Rosas", "Centro", "Francisco I",
        "Matadero", "Esperanza", "Villa Orestina", "Los Chacales", "Laguna Bosco", "Cruz del Sur", "Ñapinda", "Santa Clara"]
print(E[["dia", "sensor", "rio_m"] + cols].round(0).to_string(index=False))
