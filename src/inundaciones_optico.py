"""Anegamientos con fotos ópticas (Landsat desde 1984 y Sentinel-2 desde 2016) por radio urbano.

Entrada: data/provincias/18/inundaciones/optico_<ciudad>.zip (celda 9 de Colab): máscaras de 10 m por foto
(bit 1 MNDWI>0, bit 2 MNDWI>0,2, bit 4 agua según el satélite, 128 nube/sombra/sin dato), lluvia diaria desde 1980 y río.

Método:
  - Familias de sensor: Landsat 4-5-7 (TM/ETM+), Landsat 8-9 (OLI) y Sentinel-2. Cada una ve el agua un poco distinto.
  - Agua permanente: píxel con agua en más del 40% de las fotos secas (base) de su familia.
  - Anegado en una foto: agua clara (MNDWI>0,2) en un píxel despejado que en las fotos secas de esa familia casi nunca tiene agua
    (menos del 10%). Se mide sobre la parte despejada de cada radio.
  - Lluvia del evento: los dos días anteriores a la foto (previa_2d) más el mismo día hasta la mañana no se puede
    separar con lluvia diaria, así que se usa lluvia_3d (incluye el día) como en la selección; carga del suelo: 30 días antes.
  - Comparación por épocas con pares de fotos con lluvia y carga parecidas (como en src/inundaciones_escenarios.py).
Uso: python src/inundaciones_optico.py corrientes 18021020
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

F = pd.read_csv(io.BytesIO(leer("fotos.csv")))
F = F[F.guardada == 1].copy()
F["dia"] = pd.to_datetime(F.fecha).dt.tz_convert("America/Argentina/Buenos_Aires").dt.date.astype(str)
F["familia"] = np.select([F.satelite.str.contains("landsat-[457]", regex=True), F.satelite.str.contains("landsat-[89]", regex=True)],
                         ["Landsat TM/ETM+", "Landsat OLI"], "Sentinel-2")
E = pd.read_csv(io.BytesIO(leer("fotos_elegidas.csv"))).drop_duplicates("dia")
F = F.merge(E[["dia", "motivo", "rio"]].rename(columns={"rio": "rio_m"}), on="dia", how="left")
ll = pd.read_csv(io.BytesIO(leer("lluvia_diaria_1980.csv"))).set_index("time").precipitation_sum.fillna(0)
ll.index = ll.index.astype(str)
F["lluvia_3d"] = F.dia.map(ll.rolling(3).sum()).round(1)
F["previa_2d"] = F.dia.map(ll.shift(1).rolling(2).sum()).round(1)
F["carga_30d"] = F.dia.map(ll.shift(3).rolling(30).sum()).round(1)
F["lluvia_7d"] = F.dia.map(ll.rolling(7).sum()).round(1)
F = F.sort_values("fecha").drop_duplicates("dia").reset_index(drop=True)
cargar = lambda f: np.load(io.BytesIO(leer("img/" + f)))["m"]
print(CIUDAD, len(G), "radios;", len(F), "fotos:", F.familia.value_counts().to_dict())

# frecuencia de agua en fotos secas, por familia. En Goya la base seca es además con río por debajo de 4,5 m:
# si no, las crecidas (1998, 2016) entran en la base y el agua que dejan pasa por "normal".
RIO_BASE = {"goya": 4.5}.get(CIUDAD)
F["seco_base"] = (F.lluvia_7d < 5) & ((F.rio_m < RIO_BASE) | F.rio_m.isna() if RIO_BASE else True)
seco = F.seco_base
FREQ = {}
for fam, q in F[seco].groupby("familia"):
    agua = np.zeros((H, W), "uint16"); vis = np.zeros((H, W), "uint16")
    for f in q.archivo:
        m = cargar(f); v = m != 128; vis += v; agua += ((m & 2) > 0) & v
    FREQ[fam] = (agua / np.maximum(vis, 1), vis)
    print(f"  base seca {fam}: {len(q)} fotos")
todas = sum(FREQ[k][0] * FREQ[k][1] for k in FREQ) / np.maximum(sum(FREQ[k][1] for k in FREQ), 1)
perm = todas > 0.40

from scipy.ndimage import distance_transform_edt
dist_perm = distance_transform_edt(~perm) * 10 * (abs(T.a) / 10)
lejos = (dist_perm > 4000) & ~urb; cerca = (dist_perm <= 500) & ~perm; centro = urb & (dist_perm > 1500)
pct_lejos, pct_cerca, pct_centro, u_mn, u_qa = [], [], [], [], []
pct, claro, por_radio = [], [], np.full((len(F), len(G) + 1), np.nan, dtype="float32")
for i, r in F.iterrows():
    m = cargar(r.archivo)
    fr, vis = FREQ.get(r.familia, (todas, None))
    v = (m != 128) & urb & ~perm
    a = ((m & 2) > 0) & (fr < 0.10) & v                     # agua clara (MNDWI > 0,2): menos falsas alarmas en techos y asfalto
    vv = m != 128; ww = ((m & 2) > 0) & vv
    pct_lejos.append(100 * (ww & lejos).sum() / max((vv & lejos).sum(), 1)); pct_cerca.append(100 * (ww & cerca).sum() / max((vv & cerca).sum(), 1))
    pct_centro.append(100 * (ww & centro).sum() / max((vv & centro).sum(), 1))
    vu = vv & urb; u_mn.append(100 * (ww & vu).sum() / max(vu.sum(), 1)); u_qa.append(100 * (((m & 4) > 0) & vu).sum() / max(vu.sum(), 1))
    claro.append(v.sum() / max((urb & ~perm).sum(), 1))
    pct.append(100 * a.sum() / max(v.sum(), 1))
    cnt_v = np.bincount(R[v], minlength=len(G) + 1); cnt_a = np.bincount(R[a], minlength=len(G) + 1)
    ok = cnt_v >= 0.6 * np.bincount(R[urb & ~perm], minlength=len(G) + 1)       # radio despejado en al menos 60%
    por_radio[i, ok] = 100 * cnt_a[ok] / np.maximum(cnt_v[ok], 1)
F["claro_urbano"] = np.round(claro, 3); F["pct_anegado"] = np.round(pct, 3)
# fotos con niebla o nubes finas que la máscara no detecta: el índice MNDWI marca "agua" en la ciudad, pero la
# clasificación propia del satélite (que exige infrarrojo cercano bajo, como el agua de verdad) no la ve.
# El agua real, también en el Centro, la marcan las dos. (Antes se descartaba por agua en la parte alta de la ciudad,
# y eso tiraba anegamientos reales del Centro.)
F["pct_lejos_4km"] = np.round(pct_lejos, 2); F["pct_ciudad_alta"] = np.round(pct_centro, 2); F["pct_cerca_500m"] = np.round(pct_cerca, 2)
F["urb_mndwi"] = np.round(u_mn, 2); F["urb_agua_satelite"] = np.round(u_qa, 2)
F["descartada"] = (F.urb_mndwi > 5) & (F.urb_agua_satelite < 0.15 * F.urb_mndwi)
F["revisar"] = ~F.descartada & (F.pct_ciudad_alta >= 5)     # agua en la parte alta: real, pero conviene confirmarla
print("fotos descartadas por niebla o nubes finas (el satélite no ve el agua que marca el índice):", int(F.descartada.sum()),
      F[F.descartada].dia.tolist())
por_radio[F.descartada.values] = np.nan
F_todas = F.copy(); F = F[~F.descartada].reset_index(drop=True); por_radio = por_radio[~F_todas.descartada.values]
F_todas.to_csv(f"{S}/{CIUDAD}_optico_fotos.csv", index=False)
pd.DataFrame(por_radio[:, 1:].round(2), index=F.dia, columns=G.radio.values).to_csv(f"{S}/{CIUDAD}_optico_radios_por_fecha.csv")

F["epoca"] = pd.cut(F.dia.str[:4].astype(int), [1983, 1999, 2012, 2026], labels=["1984-1999", "2000-2012", "2013-2026"]).astype(str)
lluv = F[F.lluvia_3d >= 20]
print("\nfotos con 20 mm o más en tres días:", len(lluv))
print(lluv.sort_values("lluvia_3d", ascending=False)[["dia", "familia", "lluvia_3d", "previa_2d", "carga_30d", "claro_urbano", "pct_anegado"]]
      .head(20).to_string(index=False))
print("\nanegado medio por época (fotos con lluvia / secas):")
print(F.assign(tipo=np.where(F.lluvia_3d >= 20, "con lluvia", np.where(F.lluvia_7d < 5, "seca", "otra")))
      .groupby(["epoca", "tipo"]).pct_anegado.agg(["mean", "median", "count"]).round(3).to_string())

# pares comparables entre épocas: cada foto con lluvia de 2013-2026 contra las de épocas anteriores
def parecido(x, y, a, r): return abs(x - y) <= max(a, r * max(x, y))
pares = []
for _, b in lluv[lluv.epoca == "2013-2026"].iterrows():
    for _, a in lluv[lluv.epoca != "2013-2026"].iterrows():
        if parecido(a.lluvia_3d, b.lluvia_3d, 12, 0.3) and parecido(a.carga_30d, b.carga_30d, 25, 0.35):
            pares.append({"antes": a.dia, "epoca_antes": a.epoca, "ahora": b.dia, "lluvia_antes": a.lluvia_3d, "lluvia_ahora": b.lluvia_3d,
                          "carga_antes": a.carga_30d, "carga_ahora": b.carga_30d, "anegado_antes": a.pct_anegado, "anegado_ahora": b.pct_anegado})
P = pd.DataFrame(pares); P.to_csv(f"{S}/{CIUDAD}_optico_pares.csv", index=False)
res = {"ciudad": CIUDAD, "fotos": len(F), "fotos_con_lluvia": len(lluv)}
if len(P):
    rng = np.random.default_rng(1); d = (P.anegado_ahora - P.anegado_antes).values; fe = P.ahora.unique()
    bs = [np.concatenate([d[P.ahora.values == x] for x in rng.choice(fe, len(fe))]).mean() for _ in range(2000)]
    res["pares"] = {"n": len(P), "fechas_ahora": int(len(fe)), "fechas_antes": int(P.antes.nunique()),
                    "anegado_antes_medio": round(P.anegado_antes.mean(), 3), "anegado_ahora_medio": round(P.anegado_ahora.mean(), 3),
                    "diferencia_media": round(d.mean(), 3), "ic90": [round(np.percentile(bs, 5), 3), round(np.percentile(bs, 95), 3)]}
    # por radio
    X = pd.DataFrame(por_radio[:, 1:], index=F.dia, columns=G.radio.astype(str).values)
    A_, B_ = X.loc[P.antes.values].values, X.loc[P.ahora.values].values
    okp = ~np.isnan(A_) & ~np.isnan(B_)
    ant = (A_ >= 5) & okp; aho = (B_ >= 5) & okp
    RP = pd.DataFrame({"radio": X.columns, "pares_validos": okp.sum(0), "solo_antes": (ant & ~aho).sum(0),
                       "solo_ahora": (~ant & aho).sum(0), "los_dos": (ant & aho).sum(0)})
    RP["lectura"] = np.select([(RP.solo_antes >= 2) & (RP.solo_ahora == 0), (RP.solo_ahora >= 2) & (RP.solo_antes == 0), RP.los_dos >= 2],
                              ["antes se anegaba y ahora no", "antes no y ahora sí", "se anega en las dos épocas"], "sin señal clara")
    RP.to_csv(f"{S}/{CIUDAD}_optico_radios_antes_ahora.csv", index=False)
    res["radios_antes_ahora"] = RP.lectura.value_counts().to_dict()
    print("\npares:", json.dumps(res["pares"], ensure_ascii=False)); print(RP.lectura.value_counts().to_string())
    print(RP[RP.lectura != "sin señal clara"].sort_values(["lectura", "solo_antes"], ascending=False).to_string(index=False))
json.dump(res, open(f"{S}/{CIUDAD}_optico_resumen.json", "w"), indent=1, ensure_ascii=False, default=str)
