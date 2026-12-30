"""Lagunas que se perdieron y anegamiento por lluvia sobre suelo que siempre fue seco (fotos ópticas 1986-2026).

Con las fotos secas (menos de 5 mm en la semana) de cada época se mide en cada píxel con qué frecuencia hubo agua:
  - laguna o bañado perdido: agua en 25% o más de las fotos secas de 1984-1999 y en menos de 5% de las de 2013-2026.
  - suelo siempre seco: menos de 10% de agua en las fotos secas de todas las épocas.
El anegamiento por lluvia se vuelve a medir solo sobre suelo siempre seco, y contra la base seca del mismo satélite
en años cercanos (±4), para comparar épocas sin que pese el relleno de lagunas ni el cambio de satélite.
Uso: python src/inundaciones_optico_lagunas.py corrientes 18021020
"""
import sys as _s, os as _o; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__)))
import io, json, sys, zipfile, warnings
import numpy as np, pandas as pd, geopandas as gpd
import rasterio.features
from rasterio.transform import Affine
warnings.filterwarnings("ignore")
import areas

CIUDAD, CODLOC = sys.argv[1], int(sys.argv[2])
S = "salidas/provincias/18/inundaciones"
Z = zipfile.ZipFile(f"data/provincias/18/inundaciones/optico_{CIUDAD}.zip"); RAIZ = f"optico_{CIUDAD}/"
leer = lambda n: Z.read(RAIZ + n)
grid = json.loads(leer("grilla.json")); T = Affine(*grid["transform"]); W, H = grid["ancho"], grid["alto"]
areas.AREA = CODLOC
G = gpd.read_file("data/provincias/18/cartografia/radios2022_ctes.shp")
G["radio"] = pd.to_numeric(G.LINK, errors="coerce")
G = G[G.radio.isin(areas.radios_2022())].to_crs(grid["epsg"]).reset_index(drop=True)
G["idx"] = np.arange(1, len(G) + 1)
R = rasterio.features.rasterize(zip(G.geometry, G.idx), out_shape=(H, W), transform=T, fill=0, dtype="int32")
urb = R > 0
F = pd.read_csv(f"{S}/{CIUDAD}_optico_fotos.csv")
F = F[~F.descartada].copy()
F["anio"] = F.dia.str[:4].astype(int)
F["sat"] = F.satelite.str.replace(r"Sentinel-2.", "Sentinel-2", regex=True)
F["epoca"] = pd.cut(F.anio, [1983, 1999, 2012, 2026], labels=["1984-1999", "2000-2012", "2013-2026"]).astype(str)
cargar = lambda f: np.load(io.BytesIO(leer("img/" + f)))["m"]

seco = F[F.seco_base.astype(bool)] if "seco_base" in F else F[F.lluvia_7d < 5]
FE = {}
for ep, q in seco.groupby("epoca"):
    a = np.zeros((H, W), "uint16"); v = np.zeros((H, W), "uint16")
    for f in q.archivo:
        m = cargar(f); vv = m != 128; v += vv; a += ((m & 2) > 0) & vv
    FE[ep] = a / np.maximum(v, 1)
    print(f"fotos secas {ep}: {len(q)}")
perdida = (FE["1984-1999"] >= 0.25) & (FE["2013-2026"] < 0.05)
nueva = (FE["1984-1999"] < 0.05) & (FE["2013-2026"] >= 0.25)
siempre_seco = np.all([FE[e] < 0.10 for e in FE], axis=0)
px_km2 = 1e-4
print(f"dentro de los radios urbanos: lagunas/bañados perdidos {(perdida & urb).sum() * px_km2:.2f} km2, "
      f"agua nueva {(nueva & urb).sum() * px_km2:.2f} km2, suelo siempre seco {(siempre_seco & urb).sum() * px_km2:.1f} km2 "
      f"de {urb.sum() * px_km2:.1f} km2")
area = np.bincount(R[urb], minlength=len(G) + 1)[1:]
L = pd.DataFrame({"radio": G.radio.astype(str), "km2": (area * px_km2).round(3),
                  "pct_laguna_perdida": (100 * np.bincount(R[urb & perdida], minlength=len(G) + 1)[1:] / np.maximum(area, 1)).round(1),
                  "pct_agua_nueva": (100 * np.bincount(R[urb & nueva], minlength=len(G) + 1)[1:] / np.maximum(area, 1)).round(1),
                  "pct_agua_seca_1984_1999": (100 * np.bincount(R[urb], weights=FE["1984-1999"][urb], minlength=len(G) + 1)[1:] / np.maximum(area, 1)).round(1),
                  "pct_agua_seca_2013_2026": (100 * np.bincount(R[urb], weights=FE["2013-2026"][urb], minlength=len(G) + 1)[1:] / np.maximum(area, 1)).round(1)})
L.to_csv(f"{S}/{CIUDAD}_lagunas_perdidas_por_radio.csv", index=False)
G[["radio", "geometry"]].assign(radio=G.radio.astype(str)).merge(L, on="radio").to_file(f"{S}/{CIUDAD}_lagunas_perdidas.gpkg", driver="GPKG")
np.save(f"{S}/{CIUDAD}_laguna_perdida.npy", perdida)
print("radios con 5% o más de su superficie en lagunas o bañados perdidos:", int((L.pct_laguna_perdida >= 5).sum()))

# anegamiento por lluvia solo sobre suelo siempre seco, contra la base seca del mismo satélite (±4 años)
util = urb & siempre_seco
idx = R[util]; area_u = np.bincount(idx, minlength=len(G) + 1)
pct, por_radio = [], np.full((len(F), len(G)), np.nan, "float32")
for i, (f, fam) in enumerate(zip(F.archivo, F.familia)):
    m = cargar(f); v = (m != 128)[util]; a = ((m & 2) > 0)[util] & v
    pct.append(100 * a.sum() / max(v.sum(), 1))
    cv = np.bincount(idx[v], minlength=len(G) + 1); ca = np.bincount(idx[a], minlength=len(G) + 1)
    ok = cv >= 0.6 * area_u
    por_radio[i, ok[1:]] = (100 * ca / np.maximum(cv, 1))[1:][ok[1:]]
F["pct_anegado_suelo_seco"] = np.round(pct, 3)
sec = F[F.lluvia_7d < 5]
def base(r):
    q = sec[(sec.sat == r.sat) & ((sec.anio - r.anio).abs() <= 4)]
    return q.pct_anegado_suelo_seco.median() if len(q) >= 3 else np.nan
F["base"] = F.apply(base, axis=1); F["exceso"] = F.pct_anegado_suelo_seco - F.base
F.to_csv(f"{S}/{CIUDAD}_optico_suelo_seco.csv", index=False)
fuerte = F[F.lluvia_3d >= 40]
print("\nlluvias de 40 mm o más (exceso de superficie anegada sobre suelo siempre seco, puntos %):")
print(fuerte.sort_values("dia")[["dia", "sat", "lluvia_3d", "carga_30d", "pct_anegado_suelo_seco", "base", "exceso"]].round(3).to_string(index=False))
print(fuerte.groupby("epoca").exceso.agg(["mean", "median", "count"]).round(3))
# radios: exceso por época con lluvias de 30 mm o más
X = pd.DataFrame(por_radio, index=F.dia, columns=G.radio.astype(str))
bx = {}
for ep in ["1984-1999", "2000-2012", "2013-2026"]:
    q = F[(F.epoca == ep) & (F.lluvia_3d >= 30)].dia; s0 = F[(F.epoca == ep) & (F.lluvia_7d < 5)].dia
    bx[ep] = (X.loc[q].mean() - X.loc[s0].median()).round(2)
RX = pd.DataFrame(bx); RX.index.name = "radio"; RX = RX.reset_index().merge(L[["radio", "pct_laguna_perdida"]], on="radio")
RX.to_csv(f"{S}/{CIUDAD}_optico_suelo_seco_radios_por_epoca.csv", index=False)
json.dump({"lagunas_perdidas_km2": round(float((perdida & urb).sum() * px_km2), 2), "agua_nueva_km2": round(float((nueva & urb).sum() * px_km2), 2),
           "suelo_siempre_seco_km2": round(float(util.sum() * px_km2), 1),
           "exceso_lluvia_40mm_por_epoca": fuerte.groupby("epoca").exceso.agg(["mean", "median", "count"]).round(3).to_dict("index")},
          open(f"{S}/{CIUDAD}_lagunas_resumen.json", "w"), indent=1, ensure_ascii=False)
