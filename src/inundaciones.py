"""Historial de inundaciones por radio urbano con radar Sentinel-1 (2015-2026), altura del río (INA) y lluvia (ERA5).

Entrada: data/provincias/18/inundaciones/inundaciones_<ciudad>.zip (celda 8 de Colab).
  - s1/*.npz: máscara de agua por pasada (bits 1/2/4 = agua con umbral -15/-18/-21 dB; 128 = sin dato)
  - s1_pasadas.csv, grilla.json, lluvia_diaria.csv, lluvia_intensidad.csv, rios_series.csv, rio_<serie>.csv

Método:
  1. Se juntan los cuadros de cada pasada y se usan solo las pasadas que cubren toda el área urbana; el modelo controla
     por órbita y por satélite.
  2. Agua "permanente" = píxeles con agua en más del 40% de las pasadas (ríos, lagunas, y superficies que el radar ve
     siempre oscuras). Inundación en una fecha = agua ese día en un píxel que no es permanente y que ese mismo grupo de
     satélites (1A-1B, 1C-1D) ve con agua menos del 10% de las veces: así no se confunde calibración con inundación.
  3. Por fecha: % del área urbana inundada y % de cada radio. Se cruza con la altura del río ese día y la lluvia previa.
  4. Modelo: log(% inundado) según altura del río, lluvia de 2 días, lluvia de 30 días y período (antes/después de 2021),
     para comparar cuánto se inunda la ciudad hoy frente a antes ante la misma lluvia y la misma crecida.
  5. Por radio: veces inundado, altura del río a partir de la cual se moja, y si es radio de la expansión 2010-2020.
Uso: python src/inundaciones.py goya 18070020
"""
import sys as _s, os as _o; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__)))
import io, json, os, sys, zipfile
import numpy as np, pandas as pd, geopandas as gpd
import rasterio.features
import warnings; warnings.filterwarnings("ignore")
from rasterio.transform import Affine
import statsmodels.formula.api as smf
import areas

CIUDAD, CODLOC = sys.argv[1], int(sys.argv[2])
UMBRAL_BIT = 2                     # -18 dB
Z = zipfile.ZipFile(f"data/provincias/18/inundaciones/inundaciones_{CIUDAD}.zip")
RAIZ = f"inundaciones_{CIUDAD}/"
SAL = f"salidas/provincias/18/inundaciones"; os.makedirs(SAL, exist_ok=True)
leer = lambda n: Z.read(RAIZ + n)

grid = json.loads(leer("grilla.json"))
T = Affine(*grid["transform"]); W, H = grid["ancho"], grid["alto"]

# ---------------------------------------------------------------- radios urbanos sobre la grilla del radar
areas.AREA = CODLOC
G = gpd.read_file("data/provincias/18/cartografia/radios2022_ctes.shp")
G["radio"] = pd.to_numeric(G.LINK, errors="coerce")
G = G[G.radio.isin(areas.radios_2022())].to_crs(grid["epsg"]).reset_index(drop=True)
G["idx"] = np.arange(1, len(G) + 1)
R = rasterio.features.rasterize(zip(G.geometry, G.idx), out_shape=(H, W), transform=T, fill=0, dtype="int32")
urb = R > 0
print(CIUDAD, len(G), "radios urbanos,", round(urb.sum() * 100 / 1e6, 1), "km2")

# ---------------------------------------------------------------- pasadas: se juntan los cuadros de una misma pasada
M0 = pd.read_csv(io.BytesIO(leer("s1_pasadas.csv"))).drop_duplicates("archivo", keep="last")
nombres = set(n[len(RAIZ) + 3:] for n in Z.namelist() if n.startswith(RAIZ + "s1/"))
M0 = M0[M0.archivo.isin(nombres)].copy()
M0["pasada"] = M0.fecha.str[:16] + "_" + M0.orbita_relativa.astype(str)


def mosaico(archivos):
    out = None
    for f in archivos:
        m = np.load(io.BytesIO(leer("s1/" + f)))["m"]
        if out is None:
            out = m.copy()
        else:
            hueco = out == 128
            out[hueco] = m[hueco]
    return out


P = M0.groupby("pasada").agg(fecha=("fecha", "first"), plataforma=("plataforma", "first"),
                             orbita_relativa=("orbita_relativa", "first"), archivos=("archivo", list)).reset_index()
cuenta = np.zeros((H, W), dtype="uint16"); validos = np.zeros((H, W), dtype="uint16"); cob = []
for arch in P.archivos:
    m = mosaico(arch)
    v = m != 128
    cob.append(v[urb].mean())
    if cob[-1] > 0.98:
        validos += v
        cuenta += ((m & UMBRAL_BIT) > 0) & v
P["cobertura_urbana"] = cob
M = P[P.cobertura_urbana > 0.98].sort_values("fecha").reset_index(drop=True)
M["dia"] = pd.to_datetime(M.fecha).dt.tz_convert("America/Argentina/Buenos_Aires").dt.date.astype(str)
M["plataforma"] = M.plataforma.str.upper()
ORB = sorted(M.orbita_relativa.unique().tolist())
print("pasadas completas:", len(M), "de", len(P), "| por órbita:", M.orbita_relativa.value_counts().to_dict(),
      "|", M.dia.min(), "a", M.dia.max())
frec = cuenta / np.maximum(validos, 1)
perm = frec > 0.40
# Cada satélite tiene su calibración: un mismo suelo seco puede verse un poco más oscuro en uno que en otro.
# Para no confundir eso con inundación, se calcula la frecuencia de agua de cada píxel por grupo de satélite
# y solo se cuenta como inundado un píxel que ese satélite ve con agua menos del 10% de las veces.
M["grupo_sat"] = M.plataforma.str[-2:].replace({"1D": "1C", "1A": "1B"})   # 1A y 1B son gemelos; 1C y 1D tambien
FG, FS = {}, {}
for gs, q in M.groupby("grupo_sat"):
    c = np.zeros((H, W), dtype="uint16"); c1 = np.zeros((H, W), dtype="uint16")
    for arch in q.archivos:
        m = mosaico(arch)
        c += (m & UMBRAL_BIT) > 0
        c1 += (m & 1) > 0
    FG[gs] = c / len(q); FS[gs] = c1 / len(q)
print("pasadas por grupo de satélite:", M.grupo_sat.value_counts().to_dict())
print("agua permanente:", round(perm.sum() * 100 / 1e6, 1), "km2; dentro de radios urbanos:", round((perm & urb).sum() * 100 / 1e6, 2), "km2")
util = urb & ~perm
idx_util = R[util]
area_util = np.bincount(idx_util, minlength=len(G) + 1)

# deteccion sensible: el pixel baja de -15 dB cuando ese satelite casi nunca lo ve asi (menos del 5% de las veces).
# Capta agua poco profunda o mezclada con veredas y pasto (anegamientos por lluvia), con mas falsas alarmas.
pct_ciudad, pct_sens = [], []
por_radio = np.zeros((len(M), len(G) + 1), dtype="float32"); por_radio_s = np.zeros_like(por_radio)
for i, (arch, gs) in enumerate(zip(M.archivos, M.grupo_sat)):
    m = mosaico(arch)
    a = (((m & UMBRAL_BIT) > 0) & (FG[gs] < 0.10))[util]
    a1 = (((m & 1) > 0) & (FS[gs] < 0.05))[util]
    pct_ciudad.append(100 * a.mean()); pct_sens.append(100 * a1.mean())
    por_radio[i] = 100 * np.bincount(idx_util, weights=a, minlength=len(G) + 1) / np.maximum(area_util, 1)
    por_radio_s[i] = 100 * np.bincount(idx_util, weights=a1, minlength=len(G) + 1) / np.maximum(area_util, 1)
M["pct_urbano_inundado"] = np.round(pct_ciudad, 3)
M["pct_urbano_sensible"] = np.round(pct_sens, 3)
M = M.drop(columns="archivos")

# ---------------------------------------------------------------- río y lluvia
RS = pd.read_csv(io.BytesIO(leer("rios_series.csv")))
def serie_rio():
    # altura media diaria del Paraná en Goya (var 39) si está; si no, la instantánea (var 2) promediada por día
    cand = RS[RS.estacion.str.contains(CIUDAD.split("_")[0], case=False, na=False)]
    mejor = None
    for _, s in cand.sort_values("var_id", ascending=False).iterrows():
        try:
            x = pd.read_csv(io.BytesIO(leer(f"rio_{s.series_id}.csv")), header=None)
        except KeyError:
            continue
        x["dia"] = pd.to_datetime(x[0], utc=True).dt.tz_convert("America/Argentina/Buenos_Aires").dt.date.astype(str)
        d = x.groupby("dia")[x.columns[-2]].mean()
        d = d[(d > -5) & (d < 20)]
        cubre = d.index[(d.index >= M.dia.min()) & (d.index <= M.dia.max())].size
        if mejor is None or cubre > mejor[1]:
            mejor = (d, cubre, f"{s.estacion} (serie {s.series_id})")
    return mejor
rio, _, NOMBRE_RIO = serie_rio()
print("río:", NOMBRE_RIO, len(rio), "días")
LL = pd.read_csv(io.BytesIO(leer("lluvia_diaria.csv"))).rename(columns={"time": "dia"}).set_index("dia").precipitation_sum.fillna(0)
ll = LL.reindex(pd.date_range(LL.index.min(), LL.index.max()).date.astype(str)).fillna(0)
acum = lambda n: ll.rolling(n).sum()
M["rio_m"] = M.dia.map(rio)
for n in (1, 2, 3, 7, 30):
    M[f"lluvia_{n}d"] = M.dia.map(acum(n)).round(1)
# la pasada es a las 6:20: se usa la lluvia de los dias anteriores (sin el dia de la foto)
previo = lambda n: ll.shift(1).rolling(n).sum()
for n in (1, 2, 3, 7):
    M[f"previa_{n}d"] = M.dia.map(previo(n)).round(1)
M["carga_30d"] = M.dia.map(ll.shift(4).rolling(30).sum()).round(1)     # humedad del suelo: los 30 dias anteriores a esa lluvia
M["periodo"] = np.where(M.dia < "2021-01-01", "2015-2020", "2021-2026")
M.to_csv(f"{SAL}/{CIUDAD}_pasadas.csv", index=False)

# ---------------------------------------------------------------- comparación antes / hoy ante el mismo río y la misma lluvia
D = M.dropna(subset=["rio_m"]).copy()
D["y"] = np.log(D.pct_urbano_inundado + 0.05)
# controles por satélite y órbita: cada uno ve distinto; los años en que se superponen permiten separar satélite de período
mod = smf.ols("y ~ rio_m + I(rio_m**2) + lluvia_2d + lluvia_30d + C(periodo) + C(plataforma) + C(orbita_relativa)", data=D).fit(cov_type="HC1")
b = mod.params["C(periodo)[T.2021-2026]"]; ic = mod.conf_int().loc["C(periodo)[T.2021-2026]"]
cambio = 100 * (np.exp(b) - 1)
# soporte común: rangos de río que se dieron en los dos períodos
q = D.groupby("periodo").rio_m.agg(["min", "max", "median", "count"])
print(mod.summary().tables[1])
res = {
    "ciudad": CIUDAD, "orbitas": ORB, "pasadas": len(M), "con_altura_rio": len(D), "rio": NOMBRE_RIO,
    "cambio_pct_2021_2026_vs_2015_2020": round(cambio, 1),
    "ic95": [round(100 * (np.exp(ic[0]) - 1), 1), round(100 * (np.exp(ic[1]) - 1), 1)],
    "p_valor": round(float(mod.pvalues["C(periodo)[T.2021-2026]"]), 3),
    "rio_por_periodo": q.round(2).reset_index().to_dict("records"),
    "r2": round(mod.rsquared, 3),
}
# comparación simple con soporte común: pasadas con el río entre p25 y p90 de 2021-2026, por tramo de altura
lo, hi = max(q["min"].max(), 0), q["max"].min()
D["tramo_rio"] = pd.cut(D.rio_m, np.arange(np.floor(lo), np.ceil(hi) + 0.5, 0.5))
tab = D[D.lluvia_7d < 20].groupby(["tramo_rio", "periodo"], observed=True).pct_urbano_inundado.agg(["median", "count"]).unstack()
tab.to_csv(f"{SAL}/{CIUDAD}_comparacion_por_altura_rio_sin_lluvia.csv")
print(tab.round(2).to_string())
json.dump(res, open(f"{SAL}/{CIUDAD}_resumen.json", "w"), indent=1, ensure_ascii=False, default=str)

# ---------------------------------------------------------------- por radio
moj = por_radio[:, 1:] >= 5                                   # radio con 5% o más de su superficie (no permanente) con agua
ant = (M.periodo == "2015-2020").values
RR = pd.DataFrame({"radio": G.radio, "km2_util": (area_util[1:] * 1e-4).round(3),
                   "veces_inundado": moj.sum(0), "pct_pasadas_inundado": (100 * moj.mean(0)).round(1),
                   "pct_pasadas_2015_2020": (100 * moj[ant].mean(0)).round(1), "pct_pasadas_2021_2026": (100 * moj[~ant].mean(0)).round(1),
                   "pct_medio_inundado": por_radio[:, 1:].mean(0).round(2)})
r_m = M.rio_m.values
def umbral(j):
    # menor altura del río con la que el radio se mojó sin lluvia fuerte en la semana (crecida, no lluvia)
    ok = moj[:, j] & (M.lluvia_7d.values < 20) & ~np.isnan(r_m)
    return np.nanpercentile(r_m[ok], 10) if ok.sum() >= 3 else np.nan
RR["rio_desde_m"] = [round(umbral(j), 2) for j in range(len(G))]
# lluvia: sin crecida (río por debajo de la mediana), con al menos 40 mm en 2 días
sin_crec = (r_m < np.nanmedian(r_m)) & (M.lluvia_2d.values >= 40)
RR["pct_pasadas_lluvia_fuerte"] = (100 * moj[sin_crec].mean(0)).round(1) if sin_crec.sum() else np.nan
RR.to_csv(f"{SAL}/{CIUDAD}_radios.csv", index=False)
pd.DataFrame(por_radio[:, 1:].round(2), index=M.dia, columns=G.radio.values).to_csv(f"{SAL}/{CIUDAD}_radios_por_fecha.csv")
pd.DataFrame(por_radio_s[:, 1:].round(2), index=M.dia, columns=G.radio.values).to_csv(f"{SAL}/{CIUDAD}_radios_por_fecha_sensible.csv")
G[["radio", "geometry"]].merge(RR, on="radio").to_file(f"{SAL}/{CIUDAD}_radios.gpkg", driver="GPKG")
np.save(f"{SAL}/{CIUDAD}_frecuencia_agua.npy", (frec * 255).astype("uint8"))
print("pasadas con lluvia fuerte y río bajo:", int(sin_crec.sum()))
print(RR.sort_values("pct_pasadas_inundado", ascending=False).head(12).to_string(index=False))
print(json.dumps(res, ensure_ascii=False, default=str, indent=1))
