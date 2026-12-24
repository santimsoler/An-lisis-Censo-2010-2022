"""Escenarios comparables de lluvia y río: ¿qué radios se inundan por lluvia, y qué cambió entre 2016-2020 y 2021-2026?

Usa las salidas de src/inundaciones.py (por pasada y por radio). La foto del radar es a las 6:20, así que la lluvia del
evento es la de los dos días anteriores (previa_2d) y la carga del suelo la de los 30 días anteriores a esos (carga_30d).

1) Exceso por lluvia: para cada pasada con lluvia (previa_2d >= 25 mm) se busca la línea de base de pasadas secas
   (menos de 5 mm en la semana) del mismo grupo de satélites; en Goya, además, con el río a menos de 0,4 m. Exceso = mojado con lluvia
   menos mojado en seco con el mismo río. Se mira si el exceso crece con el río alto (desagote por bombeo).
2) Pares comparables: cada pasada de 2021-2026 con cada una de 2015-2020 con lluvia previa parecida (±12 mm o ±30%),
   carga del suelo parecida (±35%) y, en Goya, río parecido (±0,5 m). Por radio: en cuántos pares se mojó solo antes, solo ahora
   o en los dos. En conjunto: diferencia media de superficie mojada entre los pares, con intervalo por remuestreo.
Uso: python src/inundaciones_escenarios.py goya 18070020
"""
import sys as _s, os as _o; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__)))
import json, sys, warnings
import numpy as np, pandas as pd, geopandas as gpd
import statsmodels.formula.api as smf
warnings.filterwarnings("ignore")

CIUDAD, CODLOC = sys.argv[1], int(sys.argv[2])
S = "salidas/provincias/18/inundaciones"
M = pd.read_csv(f"{S}/{CIUDAD}_pasadas.csv")
X = {k: pd.read_csv(f"{S}/{CIUDAD}_radios_por_fecha{suf}.csv", index_col=0) for k, suf in [("principal", ""), ("sensible", "_sensible")]}
for k in X:
    X[k] = X[k][~X[k].index.duplicated()]
M = M.drop_duplicates("dia").set_index("dia")
M["grupo"] = M.plataforma.str[-2:].replace({"1D": "1C", "1A": "1B"})
# En Goya importa la combinación lluvia-río: con el río alto el desagote es por bombeo y el agua dura más.
# En Corrientes capital solo importa la lluvia: la base seca y los pares no se emparejan por altura del río.
CON_RIO = CIUDAD == "goya"
RIO_ALTO = 4.0                                        # a partir de ~4 m en el hidrómetro el exceso por lluvia aparece
TOL_RIO_BASE, TOL_RIO_PAR = (0.4, 0.5) if CON_RIO else (99, 99)
UMBRAL_RADIO = 3.0                                    # % del radio con agua (detección sensible) para contarlo mojado

# distancia de cada radio a la plaza principal, para separar casco y periferia
G = gpd.read_file(f"{S}/{CIUDAD}_radios.gpkg").to_crs(22185)
cen = pd.read_csv("data/provincias/18/centros_urbanos.csv")
c = cen[cen.codloc == CODLOC].iloc[0]
pc = gpd.GeoSeries(gpd.points_from_xy([c.lon], [c.lat]), crs=4326).to_crs(22185).iloc[0]
G["dist_plaza_km"] = (G.representative_point().distance(pc) / 1000).round(2)
G["zona"] = np.where(G.dist_plaza_km < 1.5, "casco (menos de 1,5 km de la plaza)",
                     np.where(G.dist_plaza_km < 3, "intermedia (1,5 a 3 km)", "periferia (más de 3 km)"))
G["radio"] = G.radio.astype(str)

# ---------------------------------------------------------------- 1) exceso por lluvia
seco = M[M.previa_7d < 5]
filas = []
for dia, r in M[M.previa_2d >= 25].iterrows():
    base = seco[(seco.grupo == r.grupo) & ((seco.rio_m - r.rio_m).abs() <= TOL_RIO_BASE)]
    if len(base) < 2:
        continue
    for k in ("principal", "sensible"):
        col = "pct_urbano_inundado" if k == "principal" else "pct_urbano_sensible"
        filas.append({"dia": dia, "deteccion": k, "rio_m": r.rio_m, "previa_2d": r.previa_2d, "carga_30d": r.carga_30d,
                      "con_lluvia": r[col], "base_seca": base[col].median(), "n_base": len(base),
                      "exceso": r[col] - base[col].median(), "rio_alto": r.rio_m >= RIO_ALTO})
EX = pd.DataFrame(filas)
EX.to_csv(f"{S}/{CIUDAD}_exceso_por_lluvia.csv", index=False)
ex_s = EX[EX.deteccion == "sensible"]
print(f"\n=== {CIUDAD}: exceso de superficie mojada por lluvia (detección sensible), {len(ex_s)} pasadas con 25 mm o más")
print(ex_s.sort_values("previa_2d", ascending=False)[["dia", "rio_m", "previa_2d", "carga_30d", "con_lluvia", "base_seca", "exceso"]].round(2).to_string(index=False))
inter = None
if CON_RIO and ex_s.rio_alto.sum() >= 4 and (~ex_s.rio_alto).sum() >= 4:
    inter = smf.ols("exceso ~ previa_2d * rio_alto + carga_30d", data=ex_s.assign(rio_alto=ex_s.rio_alto.astype(int))).fit(cov_type="HC1")
    print(inter.summary().tables[1])
resumen = {"ciudad": CIUDAD, "rio_alto_m": RIO_ALTO if CON_RIO else None, "pasadas_con_lluvia": int(len(ex_s)),
           "exceso_medio_rio_bajo": round(ex_s[~ex_s.rio_alto].exceso.mean(), 3) if (~ex_s.rio_alto).any() else None,
           "exceso_medio_rio_alto": round(ex_s[ex_s.rio_alto].exceso.mean(), 3) if ex_s.rio_alto.any() else None,
           "n_rio_bajo": int((~ex_s.rio_alto).sum()), "n_rio_alto": int(ex_s.rio_alto.sum())}
if inter is not None:
    t = "previa_2d:rio_alto"
    resumen["interaccion_lluvia_x_rio_alto"] = {"coef_por_mm": round(inter.params[t], 4), "p": round(inter.pvalues[t], 3)}

# por radio: dónde aparece el exceso con lluvia (sensible), comparado con su base seca
xs = X["sensible"]
exr = []
for dia, r in M[M.previa_2d >= 25].iterrows():
    base = seco[(seco.grupo == r.grupo) & ((seco.rio_m - r.rio_m).abs() <= TOL_RIO_BASE)].index
    if len(base) < 2 or dia not in xs.index:
        continue
    d = xs.loc[dia] - xs.loc[xs.index.intersection(base)].median()
    exr.append(d.rename(dia))
EXR = pd.DataFrame(exr)
if len(EXR):
    porr = pd.DataFrame({"radio": EXR.columns.astype(str), "veces_exceso_3pct": (EXR >= UMBRAL_RADIO).sum().values,
                         "exceso_medio_pct": EXR.mean().round(2).values})
    if CON_RIO:
        porr["veces_exceso_rio_alto"] = (EXR[M.loc[EXR.index].rio_m.values >= RIO_ALTO] >= UMBRAL_RADIO).sum().values
    porr = porr.merge(G[["radio", "dist_plaza_km", "zona"]], on="radio")
    porr.sort_values(["veces_exceso_3pct", "exceso_medio_pct"], ascending=False).to_csv(f"{S}/{CIUDAD}_radios_lluvia.csv", index=False)
    print("\nradios con más exceso por lluvia:")
    print(porr.sort_values(["veces_exceso_3pct", "exceso_medio_pct"], ascending=False).head(15).to_string(index=False))
    resumen["radios_con_exceso_lluvia_por_zona"] = porr[porr.veces_exceso_3pct >= 1].zona.value_counts().to_dict()

# ---------------------------------------------------------------- 2) pares comparables antes / ahora
A = M[M.periodo == "2015-2020"]; B = M[M.periodo == "2021-2026"]
def parecido(x, y, tol_abs, tol_rel):
    return abs(x - y) <= max(tol_abs, tol_rel * max(x, y))
pares = []
for db, rb in B.iterrows():
    for da, ra in A.iterrows():
        if (parecido(ra.previa_2d, rb.previa_2d, 12, 0.30) and parecido(ra.carga_30d, rb.carga_30d, 25, 0.35)
                and abs(ra.rio_m - rb.rio_m) <= TOL_RIO_PAR):
            pares.append({"antes": da, "ahora": db, "lluvia_antes": ra.previa_2d, "lluvia_ahora": rb.previa_2d,
                          "carga_antes": ra.carga_30d, "carga_ahora": rb.carga_30d, "rio_antes": ra.rio_m, "rio_ahora": rb.rio_m,
                          "mojado_antes": ra.pct_urbano_sensible, "mojado_ahora": rb.pct_urbano_sensible,
                          "escenario": "con lluvia (20 mm o más)" if min(ra.previa_2d, rb.previa_2d) >= 20 else "sin lluvia fuerte"})
P = pd.DataFrame(pares)
P.to_csv(f"{S}/{CIUDAD}_pares_comparables.csv", index=False)
rng = np.random.default_rng(1)
coleccion = {}
for esc, q in P.groupby("escenario"):
    d = (q.mojado_ahora - q.mojado_antes).values
    # remuestreo por fecha "ahora" (los pares de una misma fecha no son independientes)
    fechas = q.ahora.unique()
    bs = []
    for _ in range(2000):
        f = rng.choice(fechas, len(fechas))
        bs.append(np.concatenate([d[q.ahora.values == x] for x in f]).mean())
    coleccion[esc] = {"pares": int(len(q)), "fechas_ahora": int(len(fechas)), "fechas_antes": int(q.antes.nunique()),
                      "mojado_antes_medio": round(q.mojado_antes.mean(), 3), "mojado_ahora_medio": round(q.mojado_ahora.mean(), 3),
                      "diferencia_media": round(d.mean(), 3), "ic90": [round(np.percentile(bs, 5), 3), round(np.percentile(bs, 95), 3)]}
resumen["chequeo_colectivo_pares"] = coleccion
print("\n=== chequeo colectivo (pares comparables):"); print(json.dumps(coleccion, indent=1, ensure_ascii=False))

# por radio, en los pares con lluvia
Q = P[P.escenario.str.startswith("con lluvia")]
if len(Q):
    ant = (xs.loc[Q.antes.values].values >= UMBRAL_RADIO); aho = (xs.loc[Q.ahora.values].values >= UMBRAL_RADIO)
    RP = pd.DataFrame({"radio": xs.columns.astype(str), "pares": len(Q),
                       "solo_antes": (ant & ~aho).sum(0), "solo_ahora": (~ant & aho).sum(0), "los_dos": (ant & aho).sum(0)})
    RP["balance"] = RP.solo_ahora - RP.solo_antes
    RP["lectura"] = np.select([(RP.solo_antes >= 2) & (RP.solo_ahora == 0), (RP.solo_ahora >= 2) & (RP.solo_antes == 0),
                               RP.los_dos >= 2], ["antes se mojaba y ahora no", "antes no y ahora sí", "se moja en los dos períodos"], "sin señal clara")
    RP = RP.merge(G[["radio", "dist_plaza_km", "zona"]], on="radio")
    RP.to_csv(f"{S}/{CIUDAD}_radios_antes_ahora.csv", index=False)
    print(f"\n=== por radio, {len(Q)} pares con lluvia:"); print(RP.lectura.value_counts().to_string())
    print(RP[RP.lectura != "sin señal clara"].sort_values("balance").to_string(index=False))
    resumen["radios_antes_ahora"] = RP.lectura.value_counts().to_dict()
json.dump(resumen, open(f"{S}/{CIUDAD}_escenarios.json", "w"), indent=1, ensure_ascii=False, default=str)
print(json.dumps(resumen, indent=1, ensure_ascii=False, default=str))
