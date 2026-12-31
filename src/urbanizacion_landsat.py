"""Fecha de poblamiento de cada barrio con Landsat año por año (celda 13: mediana anual de NDVI y NDBI a 30 m).

1. Índice urbano por píxel: U = NDBI - NDVI, corregido cada año restándole la mediana de U en el campo de alrededor
   (así no influyen años más secos o húmedos ni el cambio de satélite).
2. Umbral: el que mejor separa, en 2020, los píxeles con 20% o más de superficie construida según el JRC (GHSL 2020)
   de los que no tienen nada; se controla contra GHSL 2010.
3. Por barrio y año: % de su superficie urbanizada (media móvil de 3 años).
   "Poblado desde": primer año en que llega a la mitad de su nivel de 2022-2024 y a por lo menos 10%.
Uso: python src/urbanizacion_landsat.py [goya]
"""
import sys, json, glob, os
import numpy as np, pandas as pd, geopandas as gpd, rasterio, rasterio.features
from rasterio.warp import reproject, Resampling
from rasterio.transform import Affine

CIUDAD = sys.argv[1] if len(sys.argv) > 1 else "goya"
CODLOC = {"goya": 18070020, "corrientes": 18021020}[CIUDAD]
D = f"data/provincias/18/urbanizacion/landsat/urbanizacion_landsat_{CIUDAD}"
S = "salidas/provincias/18/inundaciones"
g = json.load(open(f"{D}/grilla.json")); T = Affine(*g["transform"]); W, H = g["ancho"], g["alto"]; EP = g["epsg"]

U, AN = {}, []
for f in sorted(glob.glob(f"{D}/anio_*.npz")):
    a = int(f[-8:-4]); z = np.load(f)
    nd, nb = z["ndvi"].astype("float32"), z["ndbi"].astype("float32")
    u = np.where((nd == -128) | (nb == -128), np.nan, (nb - nd) / 100)
    U[a] = u; AN.append(a)


def ghsl(anio):
    f = f"data/provincias/18/satelite/construido/construido{anio}_{CODLOC}.tif"
    out = np.full((H, W), np.nan, "float32")
    with rasterio.open(f) as s:
        a = s.read(1).astype("float32"); a[a > 10000] = np.nan
        reproject(a, out, src_transform=s.transform, src_crs=s.crs, dst_transform=T, dst_crs=f"EPSG:{EP}",
                  resampling=Resampling.bilinear, src_nodata=np.nan, dst_nodata=np.nan)
    return out / 10000          # m2 construidos por celda de 100 m (máx. 10.000) -> fracción


G20, G10 = ghsl(2020), ghsl(2010)
campo = (G20 < 0.01) & (G10 < 0.01)
for a in AN:                                   # anomalía respecto del campo de ese año
    U[a] = U[a] - np.nanmedian(U[a][campo])


def mejor_umbral(u, gh):
    si, no = u[(gh >= 0.2) & np.isfinite(u)], u[(gh <= 0.01) & np.isfinite(u)]
    ts = np.quantile(np.concatenate([si, no]), np.linspace(0.3, 0.99, 140))
    acc = [((si > t).mean() + (no <= t).mean()) / 2 for t in ts]
    i = int(np.argmax(acc)); return ts[i], acc[i]


u20 = np.nanmedian(np.stack([U[a] for a in [2019, 2020, 2021] if a in U]), 0)
t, acc = mejor_umbral(u20, G20)
u10 = np.nanmedian(np.stack([U[a] for a in [2009, 2010, 2011] if a in U]), 0)
si, no = u10[(G10 >= 0.2) & np.isfinite(u10)], u10[(G10 <= 0.01) & np.isfinite(u10)]
print(f"umbral {t:.3f}; acierto 2020 {acc:.2f}; control 2010: construido {100*(si > t).mean():.0f}% bien, campo {100*(no <= t).mean():.0f}% bien")

Z = gpd.read_file(f"{S}/goya_barrios_vecinos_todos.gpkg")
Z = pd.concat([Z[Z.barrio != "Los Chacales"], gpd.read_file(f"{S}/goya_barrios_vecinos.gpkg").query("barrio == 'Los Chacales'")]).to_crs(EP).reset_index(drop=True)
RZ = rasterio.features.rasterize(zip(Z.geometry, range(1, len(Z) + 1)), out_shape=(H, W), transform=T, fill=0, dtype="int16")
# Los Chacales se superpone con otras zonas: se rasteriza aparte
chac = rasterio.features.rasterize([(Z[Z.barrio == "Los Chacales"].geometry.iloc[0], 1)], out_shape=(H, W), transform=T, fill=0, dtype="uint8") > 0
filas = []
for a in AN:
    urb = U[a] > t; ok = np.isfinite(U[a])
    for i, b in enumerate(Z.barrio, start=1):
        m = chac if b == "Los Chacales" else (RZ == i)
        v = (m & ok).sum()
        filas.append({"barrio": b, "anio": a, "pct_urbano": 100 * (m & ok & urb).sum() / v if v >= 0.6 * m.sum() else np.nan})
P = pd.DataFrame(filas).pivot(index="anio", columns="barrio", values="pct_urbano")
P = P.drop(index=[a for a in P.index if a < 1987]).rolling(5, center=True, min_periods=3).median()   # 1985-86: 1-2 fotos
P.round(1).to_csv(f"{S}/goya_barrios_urbanizacion_landsat_anual.csv")

res = []
for b in P.columns:
    s = P[b].dropna()
    fin = s.loc[2021:2024].mean(); ini = s.loc[1987:1991].mean()
    sube = fin - ini
    if sube >= 25:      # creció claramente desde campo: año en que pasa la mitad del camino
        desde = s[s >= ini + sube / 2].index.min(); nota = "creció desde campo"
    elif ini >= 40:
        desde = np.nan; nota = "ya urbanizado antes de 1990"
    else:
        desde = np.nan; nota = "señal débil (poca densidad o mezcla con árboles): Landsat no alcanza para fecharlo"
    hitos = {f"pct_{a}": round(s.get(a, np.nan), 1) for a in [1989, 1995, 2000, 2005, 2010, 2015, 2020, 2024]}
    res.append({"barrio": b, "poblado_desde": desde, "nota": nota, **hitos})
R = pd.DataFrame(res).sort_values(["nota", "poblado_desde"])
R.to_csv(f"{S}/goya_barrios_poblado_desde.csv", index=False)
pd.set_option("display.width", 220)
print(R.to_string(index=False))
