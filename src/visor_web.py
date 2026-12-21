# -*- coding: utf-8 -*-
"""Visor web de los radios censales 2022 de Corrientes: una pagina HTML con mapa interactivo (Leaflet), selector de
indicador, filtro por departamento y ciudad, y ficha del radio al tocarlo.

Uso: python src/visor_web.py
Salida: docs/visor/index.html y radios.json ( se puede publicar con GitHub Pages desde /docs)
"""
import json, os, glob
import numpy as np
import pandas as pd
import geopandas as gpd

S = "salidas/provincias/18"
R = pd.read_csv("salidas/goya/radios2022.csv")
R = R[R.prov == 18].merge(pd.read_csv(f"{S}/social_radios2022.csv").drop(columns=["pob", "hogares", "p65m", "h_nbi"]),
                          on="radio", how="left").copy()
V = pd.read_parquet(f"{S}/viviendas_municipio_2022.parquet")
may = lambda c: (V.groupby(["redcoden", c]).totpobv.sum().reset_index().sort_values("totpobv")
                 .groupby("redcoden").tail(1).set_index("redcoden")[c])
AU = pd.read_csv("data/provincias/18/areas_urbanas.csv")
DEP = pd.read_csv("data/provincias/18/departamentos.csv").set_index("dpto").departamento
pc = lambda a, b: (100 * R[a] / R[b].replace(0, np.nan)).round(1)
I = pd.DataFrame({
    "radio": R.radio, "dep": R.dpto.map(DEP),
    "mun": R.radio.map(may("codgl")).map(AU.drop_duplicates("codgl").set_index("codgl").municipio),
    "loc": R.radio.map(may("codloc")).map(AU.set_index("codloc").localidad).fillna("rural u otra localidad"),
    "pob": R.pob, "hog": R.hogares,
    "nbi": pc("h_nbi", "hogares"), "hac": pc("h_hac", "hogares"), "cloaca": pc("h_des_cloaca", "hogares"),
    "agua": pc("h_proc_red", "hogares"), "compu": pc("h_compu", "hogares"), "internet": pc("h_sin_internet", "hogares"),
    "sec": pc("sec20_29", "p20_29"),
    "desoc": (100 * R.desoc14m / (R.ocup14m + R.desoc14m).replace(0, np.nan)).round(1),
    "inac": pc("inac18_64", "p18_64"), "sinos": pc("sin_cobertura", "pob"), "informal": pc("asal_informal", "asalariados"),
    "jub": pc("p65m_jub", "p65m"), "madres": pc("m15_19_madre", "m15_19"),
    "men14": pc("p0_14", "pob"), "may65": pc("p65m", "pob"),
})
# social (censo 2022, social_radios2022.csv)
ram = R["ocupados"] - R["rama_Sin dato"]
I["inf_ocup"] = pc("ocup_informal", "ocupados")
I["mat"] = pc("h_mat_III_IV", "hogares"); I["tierra"] = pc("h_piso_tierra", "hogares")
I["papeles"] = pc("h_sin_papeles", "h_tenencia_resp") if "h_tenencia_resp" in R else np.nan
I["clima"] = pc("h_clima_bajo", "hogares"); I["ipmh"] = pc("h_ipmh_conv", "hogares")
for k_, c_ in [("r_agro", "rama_Agro"), ("r_com", "rama_Comercio"), ("r_cons", "rama_Construccion"),
               ("r_dom", "rama_Servicio domestico"), ("r_adm", "rama_Administracion publica"), ("r_ens", "rama_Ensenanza")]:
    I[k_] = (100 * R[c_] / ram.replace(0, np.nan)).round(1)
I["dens"] = np.nan
# escuelas y salud: distancias desde las construcciones de cada radio (salidas/<dpto>/accesibilidad_escolar.gpkg)
from scipy.spatial import cKDTree
SALUD = pd.read_csv("data/provincias/18/salud/refes_publicos_ubicados.csv").dropna(subset=["lon", "lat"])
SALUD = gpd.GeoDataFrame(geometry=gpd.points_from_xy(SALUD.lon, SALUD.lat), crs=4326).to_crs(22185)
arbol = cKDTree(np.c_[SALUD.geometry.x, SALUD.geometry.y])
esc, tip = [], []
for gp in glob.glob("salidas/*/accesibilidad_escolar.gpkg"):
    if "/goya/" in gp and False:
        continue
    Rr = gpd.read_file(gp, layer="accesibilidad_escolar")
    Cc = gpd.read_file(gp, layer="casas").to_crs(22185)
    d_, _ = arbol.query(np.c_[Cc.geometry.x, Cc.geometry.y])
    w_ = Cc.m2.clip(lower=20)
    ks = ((d_ * w_).groupby(Cc.radio.to_numpy()).sum() / w_.groupby(Cc.radio.to_numpy()).sum() / 1000)
    esc.append(pd.DataFrame({"radio": Rr.radio, "km_prim": Rr.km_prim.round(2), "km_sec": Rr.km_sec.round(2),
                             "noasis": (100 * Rr.noasis13_17 / Rr.p13_17.replace(0, np.nan)).round(1),
                             "km_salud": Rr.radio.map(ks).round(2)}))
    ga = gp.replace("accesibilidad_escolar.gpkg", "analisis_social.gpkg")
    if os.path.exists(ga):
        t_ = gpd.read_file(ga, layer="radios2022")
        if "tipologia" in t_:
            tip.append(t_[["radio", "tipologia"]])
ESC = pd.concat(esc).drop_duplicates("radio")
I = I.merge(ESC, on="radio", how="left")
if tip:
    I = I.merge(pd.concat(tip).drop_duplicates("radio"), on="radio", how="left")
car = pd.read_csv(f"{S}/Carencias_y_oferta_radios_2022.csv")[["radio", "categoria"]]
I = I.merge(car, on="radio", how="left")
rh = pd.read_csv(f"{S}/Riesgo_hidrico_radios_2022.csv")[["radio", "alt_media", "pct_expuesta"]]
I = I.merge(rh.rename(columns={"alt_media": "altura", "pct_expuesta": "expuesta"}).round(1), on="radio", how="left")
eco = pd.read_csv(f"{S}/Economia_radios_2022.csv")[["radio", "empleo_cercano_100", "comercios_1000hab"]]
I = I.merge(eco.rename(columns={"empleo_cercano_100": "empleo_cerca", "comercios_1000hab": "comercios"}).round(1), on="radio", how="left")
# otros indicadores del atlas social que no estaban
I["inac2554"] = pc("inac25_54", "p25_54")
I["r_ind"] = (100 * R["rama_Industria"] / ram.replace(0, np.nan)).round(1)
I["r_sal"] = (100 * R["rama_Salud"] / ram.replace(0, np.nan)).round(1)
I["pnc"] = pc("p18_59_solo_otra_pension", "p18_59")
I["r_hot"] = (100 * R["rama_Hoteles y restaurantes"] / ram.replace(0, np.nan)).round(1)
I["r_tra"] = (100 * R["rama_Transporte"] / ram.replace(0, np.nan)).round(1)
# migracion por radio (salidas/<dpto>/migracion_radios2022.csv)
mig = pd.concat([pd.read_csv(f) for f in glob.glob("salidas/*/migracion_radios2022.csv")]).drop_duplicates("radio")
I = I.merge(pd.DataFrame({"radio": mig.radio,
                          "m_llego": (100 * mig.migr5 / mig.pob5m.replace(0, np.nan)).round(1),
                          "m_prov": (100 * mig.migr5_otraprov / mig.pob5m.replace(0, np.nan)).round(1),
                          "m_ext": (100 * mig.migr5_exterior / mig.pob5m.replace(0, np.nan)).round(1)}), on="radio", how="left")
I["m_fuera"] = (100 * I.radio.map(mig.set_index("radio").nac_fuera_ctes) / I.pob.replace(0, np.nan)).round(1)
# bolsones de pobreza (LISA, src/segregacion.py)
SEGR = pd.read_csv(f"{S}/Segregacion_radios_2010_2022.csv")
I["lisa"] = I.radio.map(SEGR[SEGR.anio == 2022].drop_duplicates("radio").set_index("radio").lisa)
# zona de la ciudad desde la plaza principal (src/analisis_social.py)
ZON = pd.concat([gpd.read_file(f, layer="zonas")[["zona", "geometry"]].to_crs(22185).assign(arch=f)
                 for f in glob.glob("salidas/*/analisis_social.gpkg")])
# economia: radios con NBI alto y poco empleo formal cerca, con los umbrales de cada ciudad (como en src/economia.py)
ER = pd.read_csv(f"{S}/Economia_radios_2022.csv")
ER["codloc"] = ER.radio.map(may("codloc"))
cat_e = {}
for cl, q in ER[ER.codloc.isin(AU[AU.mapa].codloc) if "mapa" in AU else ER.codloc.notna()].groupby("codloc"):
    nbi_c = 100 * q.h_of_nbi_tot.sum() / q.hogares.sum()
    alto = (q.pct_nbi >= max(1.5 * nbi_c, 10)) & (q.hogares >= 20)
    bajo = q.empleo_cercano_100 < 0.5 * q.empleo_cercano_100.median()
    cat_e.update(zip(q.radio, np.select([alto & bajo, alto, bajo], ["NBI alto y poco empleo formal cerca", "NBI alto",
                                                                   "poco empleo formal cerca"], "resto")))
I["eco_cat"] = I.radio.map(cat_e)

G = gpd.read_file("data/provincias/18/cartografia/radios2022_ctes.shp").to_crs(22185)
G["radio"] = pd.to_numeric(G.LINK, errors="coerce")
G = G[["radio", "geometry"]].merge(I, on="radio")
G["dens"] = (G.pob / (G.area / 1e6)).round(1)
pz = gpd.sjoin(gpd.GeoDataFrame(G[["radio"]], geometry=G.representative_point(), crs=22185), ZON, predicate="within")
G["zona_det"] = G.radio.map(pz.drop_duplicates("radio").set_index("radio").zona)
G["zona"] = G.zona_det.str.split(" ").str[0]
G["geometry"] = G.geometry.simplify(12)
G = G.to_crs(4326)


def red(c):
    return [red(x) for x in c] if isinstance(c[0], list) else [round(c[0], 5), round(c[1], 5)]


def a_geojson(G):
    gj = json.loads(G.to_json(drop_id=True))
    for f in gj["features"]:
        f["geometry"]["coordinates"] = red(f["geometry"]["coordinates"])
        f["properties"] = {k: (None if isinstance(v, float) and not np.isfinite(v) else v) for k, v in f["properties"].items()}
    return gj


gj = a_geojson(G)

# ---------------------------------------------------------------- censo 2010 (radios 2010, censo completo)
R1 = pd.read_csv(f"{S}/radios2010_completo.csv")
p1 = lambda a, b: (100 * R1[a] / R1[b].replace(0, np.nan)).round(1)
loc10 = SEGR[SEGR.anio == 2010].drop_duplicates("radio").set_index("radio")
I1 = pd.DataFrame({"radio": R1.radio, "dep": R1.dpto.map(DEP), "pob": R1.pob, "hog": R1.hogares,
                   "loc": R1.radio.map(loc10.codloc).map(AU.set_index("codloc").localidad).fillna("rural u otra localidad"),
                   "nbi": p1("h_nbi", "hogares"), "hac": p1("h_hac", "hogares"), "cloaca": p1("h_des_cloaca", "hogares"),
                   "agua": p1("h_proc_red", "hogares"), "compu": p1("h_compu", "hogares"), "sec": p1("sec20_29", "p20_29"),
                   "desoc": (100 * R1.desoc14m / (R1.ocup14m + R1.desoc14m).replace(0, np.nan)).round(1),
                   "inac": p1("inac18_64", "p18_64"), "inac2554": p1("inac25_54", "p25_54"),
                   "men14": p1("p0_14", "pob"), "may65": p1("p65m", "pob"), "lisa": R1.radio.map(loc10.lisa)})
cre = pd.concat([gpd.read_file(f, layer="crecimiento_radios2010").drop(columns="geometry")
                 for f in glob.glob("salidas/*/analisis_social.gpkg")]).drop_duplicates("radio").set_index("radio")
I1["crec_pob"] = I1.radio.map(cre["crec_pob_%"]).replace([np.inf, -np.inf], np.nan).round(1)
I1["crec_hog"] = I1.radio.map(cre["crec_hog_%"]).replace([np.inf, -np.inf], np.nan).round(1)
I1["zona_det"] = I1.radio.map(cre.zona); I1["zona"] = I1.zona_det.str.split(" ").str[0]
G1 = gpd.read_file("data/provincias/18/cartografia/radios2010_ctes.shp").to_crs(22185)
G1["radio"] = pd.to_numeric(G1.COD_2010, errors="coerce")
G1 = G1[["radio", "geometry"]].merge(I1, on="radio")
G1["dens"] = (G1.pob / (G1.area / 1e6)).round(1)
G1["geometry"] = G1.geometry.simplify(12)
gj10 = a_geojson(G1.to_crs(4326))

# ---------------------------------------------------------------- puntos: escuelas, salud publica y empresas formales
esc = pd.concat([pd.read_csv(f) for f in glob.glob("salidas/*/escuelas_*.csv")]).drop_duplicates("cueanexo")
esc = esc[esc.lat.notna()]
PUN = {"escuelas": [{"y": round(r.lat, 5), "x": round(r.lon, 5), "n": str(r.nombre).title(), "nv": str(r.niveles),
                     "s": str(r.Sector), "p": int(bool(r.primario)), "e": int(bool(r.secundario))} for r in esc.itertuples()]}
sal = pd.read_csv(f"{S}/salud_establecimientos_ubicados.csv")
sal = sal[sal.x.notna() & sal.y.notna()]
sal = gpd.GeoDataFrame(sal, geometry=gpd.points_from_xy(sal.x, sal.y), crs=22185).to_crs(4326)
PUN["salud"] = [{"y": round(g.y, 5), "x": round(g.x, 5), "n": str(n).title(), "t": str(t)}
                for g, n, t in zip(sal.geometry, sal.ESTABLECIMIENTO_NOMBRE, sal.nivel)]
cep = pd.read_csv("data/provincias/18/economia/cep_distribucion_establecimientos_productivos_sexo.csv")
cep = cep[cep.anio == cep.anio.max()].merge(pd.read_csv("data/provincias/18/economia/cep_actividades_establecimientos.csv")[["clae6", "clae6_desc"]],
                                             on="clae6", how="left")
PUN["empresas"] = [{"y": r.lat, "x": r.lon, "t": r.empleo[0], "a": str(r.clae6_desc).capitalize()[:70]} for r in cep.itertuples()]
print("puntos:", {k: len(v) for k, v in PUN.items()})

# ---------------------------------------------------------------- resumen por departamento y por ciudad
def limpio(d):
    return {k: (None if (isinstance(v, float) and np.isnan(v)) else (round(v, 1) if isinstance(v, float) else v)) for k, v in d.items()}


RES = {"dep": {}, "loc": {}}
ED = pd.read_csv(f"{S}/Economia_departamentos.csv")
MD = pd.read_csv(f"{S}/Migracion_departamentos_2010_2022.csv").rename(columns={"Unnamed: 0": "departamento"}).set_index("departamento")
EA = pd.read_csv(f"{S}/Escuelas_acceso_departamentos.csv").rename(columns={"Unnamed: 0": "departamento"}).set_index("departamento")
SA = pd.read_csv(f"{S}/Salud_acceso_departamentos.csv").rename(columns={"Unnamed: 0": "departamento"}).set_index("departamento")
for r in ED.itertuples():
    d = r.departamento
    x = {"Empleo privado registrado (CEP XXI 2022)": r.empleo_cep, "  cada 100 hab. de 18 a 64": r.empleo_privado_registrado_cada_100_hab_18_64,
         "Empresas formales": r.establecimientos_cep, "Empresas exportadoras": r.exportadoras,
         "Rama con mas empleo formal": str(r.rama_con_mas_empleo_formal).split(";")[0],
         "Asalariados sin aportes (censo, %)": r.censo_pct_asalariados_sin_aportes,
         "Comercios y servicios c/1.000 hab.": r.comercios_servicios_cada_1000_hab}
    for an in (2010, 2022, 2026):
        c = f"depositos_por_hab_indice_{an}"
        if c in ED:
            x[f"Depositos por hab. {an} (prov. = 100)"] = getattr(r, c)
    for t, src in [("Migracion", MD), ("Escuelas", EA), ("Salud", SA)]:
        if d in src.index:
            for k, v in src.loc[d].items():
                if isinstance(v, (int, float, np.integer, np.floating)) and "poblacion" not in k.lower() and "chicos" not in k:
                    x[f"{t}: {k}"] = float(v)
    RES["dep"][d] = limpio(x)
SG = pd.read_csv(f"{S}/Segregacion_areas_urbanas_2010_2022.csv")
RE = pd.read_csv(f"{S}/Riesgo_y_expansion_areas.csv").set_index("localidad")
CA = pd.read_csv(f"{S}/Carencias_y_oferta_areas_2022.csv").set_index("localidad")
MM = pd.read_excel(f"{S}/Migracion_municipios_2010_2022.xlsx", sheet_name="Resumen por municipio")
MM.columns = [c.strip() for c in MM.columns]
for loc, q in SG.groupby("localidad"):
    x = {}
    for r in q.itertuples():
        x[f"NBI {r.anio} (%)"] = r.pct_nbi
    for r in q.itertuples():
        x[f"Disimilitud {r.anio}"] = r.disimilitud
    for r in q.itertuples():
        x[f"Hogares NBI en bolsones {r.anio} (%)"] = r.pct_nbi_en_bolsones
    if loc in RE.index:
        e = RE.loc[loc]
        x.update({"Mancha urbana 2010 (km2)": e.mancha_km2_2010, "Mancha urbana 2020 (km2)": e.mancha_km2_2020,
                  "Crecimiento de la mancha (%)": e.crec_mancha_pct, "Construcciones expuestas al agua (%)": e.pct_expuestas})
    if loc in CA.index:
        for k, v in CA.loc[loc].items():
            if k.startswith("hogares NBI: NBI alto"):
                x["Hogares con NBI en radios " + k.split(": ", 1)[1]] = v
    mun = q.municipio.iloc[0]
    m = MM[MM.municipio == mun]
    if len(m):
        m = m.iloc[0]
        x[f"Municipio {mun}: se fueron 2005-2010"] = m.iloc[2]
        x["  a otra provincia"] = m.iloc[4]
        x["  % de 15 a 34 anos"] = m.iloc[5]
        x["Nacidos en el municipio que viven en otra provincia (2022, estimado)"] = m.iloc[10]
    RES["loc"][loc] = limpio({k: (float(v) if isinstance(v, (np.integer, np.floating)) else v) for k, v in x.items()})

# tablas comparativas (departamentos y ciudades)
sd22 = R.groupby("dpto")[["pob", "hogares", "h_nbi", "sec20_29", "p20_29", "asal_informal", "asalariados"]].sum()
sd10 = R1.groupby("dpto")[["pob", "hogares", "h_nbi", "sec20_29", "p20_29"]].sum()
EDi = ED.set_index("dpto")
TD = [[DEP[d], int(sd10.pob.get(d, 0)), int(sd22.pob[d]), 100 * sd10.h_nbi.get(d, np.nan) / sd10.hogares.get(d, np.nan),
       100 * sd22.h_nbi[d] / sd22.hogares[d], 100 * sd10.sec20_29.get(d, np.nan) / sd10.p20_29.get(d, np.nan),
       100 * sd22.sec20_29[d] / sd22.p20_29[d], 100 * sd22.asal_informal[d] / sd22.asalariados[d],
       EDi.empleo_privado_registrado_cada_100_hab_18_64.get(d), EDi.depositos_por_hab_indice_2022.get(d),
       EDi.comercios_servicios_cada_1000_hab.get(d)] for d in sd22.index if d in DEP.index]
TC = []
for loc, q in SG.groupby("localidad", sort=False):
    g = {r.anio: r for r in q.itertuples()}
    v = lambda an, c: getattr(g[an], c) if an in g else np.nan
    e = RE.loc[loc] if loc in RE.index else None
    TC.append([loc, DEP.get(q.dpto.iloc[0], ""), int(v(2022, "hogares")) if 2022 in g else None, v(2010, "pct_nbi"), v(2022, "pct_nbi"),
               v(2010, "disimilitud"), v(2022, "disimilitud"), v(2022, "pct_nbi_en_bolsones"),
               None if e is None else e.crec_mancha_pct, None if e is None else e.pct_expuestas])
nn = lambda x: None if x is None or (isinstance(x, float) and np.isnan(x)) else (round(float(x), 1) if not isinstance(x, str) else x)
RES["tablas"] = {
    "Departamentos": {"cols": ["Departamento", "Poblacion 2010", "Poblacion 2022", "NBI 2010 %", "NBI 2022 %", "Secundario 20-29 2010 %",
                               "Secundario 20-29 2022 %", "Asalariados sin aportes %", "Empleo formal c/100 de 18-64", "Depositos x hab. 2022 (prov.=100)",
                               "Comercios c/1.000 hab."], "filas": [[nn(x) for x in f] for f in TD]},
    "Ciudades": {"cols": ["Ciudad", "Departamento", "Hogares 2022", "NBI 2010 %", "NBI 2022 %", "Disimilitud 2010", "Disimilitud 2022",
                          "NBI en bolsones 2022 %", "Crec. mancha urbana 2010-20 %", "Construcciones expuestas %"],
                 "filas": [[nn(x) for x in f] for f in TC]}}


# ---------------------------------------------------------------- capas de contexto (para que se vea sin mapa base)
import glob
from shapely.geometry import LineString, Polygon, mapping
from shapely.ops import unary_union


def _lin(el):
    g = el.get("geometry")
    return LineString([(c["lon"], c["lat"]) for c in g]) if g and len(g) >= 2 else None


def _carga(f):
    return json.load(open(f))["elements"] if os.path.exists(f) else []


def _gj(geoms, props, tol, dec=4):
    feats = []
    for g, p in zip(geoms, props):
        g = g.simplify(tol, preserve_topology=False)
        if g.is_empty:
            continue
        m = mapping(g)
        def red2(c):
            return [red2(x) for x in c] if isinstance(c[0], (list, tuple)) else [round(c[0], dec), round(c[1], dec)]
        m = {"type": m["type"], "coordinates": red2(m["coordinates"])}
        feats.append({"type": "Feature", "geometry": m, "properties": p})
    return feats


CTX = {}
rios, lagos = [], []
for e in _carga("data/provincia_corrientes/osm/osm_agua_dpto.json"):
    t = e.get("tags", {}); ln = _lin(e)
    if ln is None:
        continue
    if t.get("waterway") in ("river",) :
        rios.append((ln, {"n": t.get("name", "")}))
    elif ln.is_closed and len(ln.coords) >= 4 and Polygon(ln.coords).area > 2e-4:
        lagos.append((Polygon(ln.coords), {"n": t.get("name", "")}))
CTX["rios"] = _gj([g for g, _ in rios], [p for _, p in rios], 0.0008)
CTX["lagos"] = _gj([g for g, _ in lagos], [p for _, p in lagos], 0.0008)
rut = [(_lin(e), e.get("tags", {})) for e in _carga("data/provincia_corrientes/osm/osm_rutas_dpto.json")]
rut = [(g, {"r": t.get("ref", "").split(";")[0], "t": 1 if t.get("highway") in ("trunk", "primary") else 2})
       for g, t in rut if g is not None and t.get("highway") in ("trunk", "primary", "secondary")]
CTX["rutas"] = _gj([g for g, _ in rut], [p for _, p in rut], 0.0005)
cal = []
for f in glob.glob("data/*/osm/osm_calles_ciudad.json"):
    for e in _carga(f):
        t = e.get("tags", {}); g = _lin(e)
        if g is None:
            continue
        pr = t.get("highway") in ("primary", "secondary", "tertiary", "trunk")
        cal.append((g, {"p": 1 if pr else 0, "n": t.get("name", "") if pr else ""}))
CTX["calles"] = _gj([g for g, _ in cal], [p for _, p in cal], 0.00004, 5)
# localidades: centro de los radios de cada area urbana del censo 2022
lug = []
Gl = gpd.read_file("data/provincias/18/cartografia/radios2022_ctes.shp")
Gl["radio"] = pd.to_numeric(Gl.LINK, errors="coerce")
loc_r = may("codloc")
for _, a in AU[AU.pob >= 1000].iterrows():
    g = Gl[Gl.radio.isin(loc_r[loc_r == a.codloc].index)]
    if g.empty:
        continue
    g = g.to_crs(22185); g = g[g.area < 3e6] if (g.area < 3e6).any() else g
    c = gpd.GeoSeries([g.union_all().centroid], crs=22185).to_crs(4326).iloc[0]
    lug.append({"n": a.localidad, "p": int(a.pob), "x": round(c.x, 4), "y": round(c.y, 4)})
CTX["lugares"] = lug
open("docs/visor/contexto.json", "w", encoding="utf-8").write(json.dumps(CTX, separators=(",", ":"), ensure_ascii=False))
print("contexto:", {k: len(v) for k, v in CTX.items()}, round(os.path.getsize("docs/visor/contexto.json") / 1e6, 1), "MB")

IND = [  # grupo, clave, nombre, mayor es peor (None: neutro; "cat": categorias)
    ("Poblacion", "dens", "Densidad (hab/km2)", None), ("Poblacion", "men14", "Poblacion de 0 a 14 (%)", None),
    ("Poblacion", "may65", "Poblacion de 65 y mas (%)", None),
    ("Poblacion", "crec_pob", "Crecimiento de la poblacion 2010-2022 (%, ciudad principal)", None),
    ("Poblacion", "crec_hog", "Crecimiento de los hogares 2010-2022 (%, ciudad principal)", None),
    ("Hogares y vivienda", "nbi", "Hogares con NBI (%)", True), ("Hogares y vivienda", "ipmh", "Hogares con privacion convergente IPMH (%)", True),
    ("Hogares y vivienda", "hac", "Hacinamiento critico (%)", True), ("Hogares y vivienda", "mat", "Materiales de calidad III y IV (%)", True),
    ("Hogares y vivienda", "tierra", "Piso de tierra (%)", True), ("Hogares y vivienda", "papeles", "Propietarios sin documentacion (%)", True),
    ("Hogares y vivienda", "agua", "Agua de red (%)", False), ("Hogares y vivienda", "cloaca", "Desague a cloaca (%)", False),
    ("Hogares y vivienda", "compu", "Con computadora (%)", False), ("Hogares y vivienda", "internet", "Sin internet (%)", True),
    ("Educacion", "sec", "20 a 29 con secundario completo (%)", False), ("Educacion", "clima", "Hogares con clima educativo bajo (%)", True),
    ("Educacion", "noasis", "13 a 17 que no asiste a la escuela (%)", True),
    ("Educacion", "km_prim", "Km por calles a la primaria mas cercana", True), ("Educacion", "km_sec", "Km por calles a la secundaria mas cercana", True),
    ("Trabajo", "desoc", "Desocupacion (%)", True), ("Trabajo", "inac", "Inactividad 18 a 64 (%)", True),
    ("Trabajo", "inac2554", "Inactividad 25 a 54 (%)", True),
    ("Trabajo", "inf_ocup", "Ocupados sin aportes jubilatorios (%)", True), ("Trabajo", "informal", "Asalariados sin descuento jubilatorio (%)", True),
    ("Trabajo", "r_agro", "Ocupados en el agro (%)", None), ("Trabajo", "r_com", "Ocupados en comercio (%)", None),
    ("Trabajo", "r_cons", "Ocupados en construccion (%)", None), ("Trabajo", "r_dom", "Ocupados en servicio domestico (%)", None),
    ("Trabajo", "r_adm", "Ocupados en administracion publica (%)", None), ("Trabajo", "r_ens", "Ocupados en ensenanza (%)", None),
    ("Trabajo", "r_ind", "Ocupados en la industria (%)", None), ("Trabajo", "r_sal", "Ocupados en salud (%)", None),
    ("Trabajo", "r_hot", "Ocupados en hoteles y restaurantes (%)", None), ("Trabajo", "r_tra", "Ocupados en transporte (%)", None),
    ("Salud y proteccion", "sinos", "Sin obra social, prepaga ni plan estatal (%)", True),
    ("Salud y proteccion", "km_salud", "Km en linea recta al centro de salud publico", True),
    ("Salud y proteccion", "jub", "65+ que cobra jubilacion o pension (%)", False),
    ("Salud y proteccion", "pnc", "18 a 59 con solo pension no contributiva u otra (%)", None),
    ("Salud y proteccion", "madres", "Madres de 15 a 19 anos (% de las mujeres)", True),
    ("Migracion", "m_llego", "Hace 5 anos vivia en otra localidad (%)", None),
    ("Migracion", "m_prov", "Hace 5 anos vivia en otra provincia (%)", None),
    ("Migracion", "m_ext", "Hace 5 anos vivia en otro pais (%)", None),
    ("Migracion", "m_fuera", "Nacidos fuera de Corrientes (%)", None),
    ("Economia", "empleo_cerca", "Empleo formal privado a menos de 1,5 km cada 100 hab. de 18 a 64", False),
    ("Economia", "comercios", "Comercios y servicios cada 1.000 habitantes", False),
    ("Territorio", "altura", "Altura sobre el nivel del agua (m, areas urbanas)", False),
    ("Territorio", "expuesta", "Construcciones bajas o que estuvieron bajo agua (%)", True),
    ("Tipologias", "tipologia", "Tipologia social del radio (relativa al departamento)", "cat"),
    ("Tipologias", "categoria", "NBI alto y lejos de la oferta publica (areas urbanas)", "cat"),
    ("Tipologias", "lisa", "Bolsones de pobreza: NBI agrupado (LISA, areas urbanas)", "cat"),
    ("Tipologias", "eco_cat", "NBI alto y poco empleo formal cerca (areas urbanas)", "cat"),
    ("Tipologias", "zona", "Zona de la ciudad desde la plaza principal", "cat"),
]
html = """<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Corrientes: atlas censal 2010-2022</title>
<meta name="claude:search" content="Atlas interactivo de los radios censales 2010 y 2022 de la provincia de Corrientes: indicadores sociales, educativos, de trabajo, salud, migracion, economia, riesgo hidrico y segregacion, con escuelas, centros de salud y empresas, y tablas comparativas por departamento y ciudad. Autor: Lic. Santiago Martinez Soler.">
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css">
<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>
<style>
:root{--azul:#12355b;--acento:#c8553d;--gris:#5b6470;--fondo:#f6f5f1;--linea:#e2e0d9}
html,body{margin:0;height:100%;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:#1b1b1b;background:var(--fondo)}
#app{display:flex;flex-direction:column;height:100%}
header{padding:10px 14px;background:var(--azul);color:#fff;display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center}
header h1{font-size:16px;margin:0 6px 0 0;font-weight:650;letter-spacing:.2px}
header h1 small{font-weight:400;opacity:.75;margin-left:6px}
select{font:inherit;font-size:13px;padding:5px 7px;border:1px solid #c9ced6;border-radius:7px;max-width:100%;background:#fff;color:#1b1b1b}
.btn{font:inherit;font-size:13px;padding:5px 11px;border-radius:7px;border:1px solid rgba(255,255,255,.55);background:transparent;color:#fff;cursor:pointer}
.btn.on{background:#fff;color:var(--azul)}
.chk{font-size:12.5px;display:flex;align-items:center;gap:4px;opacity:.95}
#cuerpo{flex:1;display:flex;min-height:0}
#map{flex:1;background:#eef0ee}
#panel{width:0;overflow:hidden;background:#fff;border-left:1px solid var(--linea);display:flex;flex-direction:column;transition:width .2s}
#panel.abierto{width:min(620px,100%)}
#panel .pest{display:flex;gap:2px;padding:10px 12px 0;border-bottom:1px solid var(--linea)}
#panel .pest button{font:inherit;font-size:13px;border:0;background:none;padding:7px 11px;cursor:pointer;color:var(--gris);border-bottom:2px solid transparent}
#panel .pest button.on{color:var(--azul);border-bottom-color:var(--acento);font-weight:600}
#panel .cont{flex:1;overflow:auto;padding:12px 14px 20px}
table.t{border-collapse:collapse;width:100%;font-size:12.5px;font-variant-numeric:tabular-nums}
table.t th{position:sticky;top:-12px;background:var(--azul);color:#fff;font-weight:600;text-align:right;padding:7px 8px;cursor:pointer;white-space:normal;vertical-align:bottom;line-height:1.25}
table.t th:first-child,table.t td:first-child{text-align:left}
table.t td{padding:5px 8px;border-bottom:1px solid var(--linea);text-align:right;white-space:nowrap}
table.t td:first-child{white-space:normal;min-width:110px}
table.t tr:nth-child(even) td{background:#faf9f6}
table.t tr:hover td{background:#fdf0e9}
table.t tr.sel td{background:#fde3d6;font-weight:600}
table.t th .fl{opacity:.7;font-size:10px}
.barra{display:inline-block;height:7px;border-radius:4px;background:var(--acento);opacity:.55;margin-left:6px;vertical-align:middle}
.ficha-t td{padding:4px 6px;border-bottom:1px solid var(--linea)}.ficha-t td:last-child{text-align:right;font-variant-numeric:tabular-nums;font-weight:600}
.ficha-t tr.g td{background:#eef2f7;color:var(--azul);font-weight:650;border-bottom:0;padding-top:8px}
h3{margin:4px 0 10px;font-size:15px;color:var(--azul)}
.ayuda{font-size:12px;color:var(--gris);margin:0 0 10px}
.leyenda{background:#fff;padding:8px 10px;border-radius:8px;box-shadow:0 1px 4px rgba(0,0,0,.25);font-size:12px;line-height:1.5;max-width:260px}
.leyenda i{display:inline-block;width:14px;height:10px;margin-right:6px;vertical-align:middle;border:1px solid #bbb}
.ficha{font-size:12.5px;line-height:1.45;min-width:230px}.ficha b{font-size:13.5px}.ficha td{padding:1px 6px 1px 0}
.ficha td:last-child{text-align:right;font-variant-numeric:tabular-nums}
.lug{background:none;border:0;box-shadow:none;font-weight:600;color:#222;text-shadow:0 0 3px #fff,0 0 3px #fff,0 0 2px #fff}.lug::before{display:none}
.num{background:rgba(255,255,255,.8);border:0;box-shadow:none;font-size:10px;padding:0 2px;color:#333}.num::before{display:none}
.leaflet-control-layers-toggle{background-image:none!important;width:auto!important;height:auto!important;padding:7px 11px;font-size:13px;color:#222;text-decoration:none}.leaflet-control-layers-toggle::after{content:"Capas y mapa base"}
.firma{position:absolute;left:10px;bottom:22px;z-index:800;background:rgba(255,255,255,.94);border-radius:10px;box-shadow:0 1px 6px rgba(0,0,0,.18);
  padding:7px 12px 7px 10px;display:flex;align-items:center;gap:9px;font-size:11.5px;color:var(--gris);pointer-events:auto}
.firma .mono{width:30px;height:30px;border-radius:50%;background:var(--azul);color:#fff;display:flex;align-items:center;justify-content:center;
  font-family:Georgia,"Times New Roman",serif;font-style:italic;font-size:14px;letter-spacing:-.5px;border:2px solid var(--acento)}
.firma b{display:block;color:var(--azul);font-family:Georgia,"Times New Roman",serif;font-size:13px;font-weight:600}
.firma a{color:var(--acento);text-decoration:none}
.pie-tabla{margin-top:16px;padding-top:10px;border-top:1px solid var(--linea);font-size:11.5px;color:var(--gris)}
@media (max-width:700px){#panel.abierto{position:absolute;inset:0;width:100%;z-index:1000}.firma{bottom:28px;font-size:10.5px}}
</style></head><body><div id="app">
<header><h1>Corrientes<small>atlas censal 2010 - 2022</small></h1>
<select id="anio"><option value="22">Censo 2022</option><option value="10">Censo 2010</option></select>
<select id="tema" title="Tema"></select><select id="ind" title="Indicador"></select><select id="dep"><option value="">Toda la provincia</option></select>
<select id="loc"><option value="">Todas las localidades</option></select>
<label class="chk"><input type="checkbox" id="nums"> N.º de radio</label>
<button class="btn" id="bTab">Tablas</button></header>
<div id="cuerpo"><div id="map" style="position:relative">
<div class="firma"><div class="mono">SMS</div><div><b>Lic. Santiago Martínez Soler</b>Economista · Goya, Corrientes · <a href="https://github.com/santimsoler" target="_blank">github.com/santimsoler</a></div></div></div>
<div id="panel"><div class="pest"><button data-p="sel" class="on">Selección</button><button data-p="Departamentos">Departamentos</button><button data-p="Ciudades">Ciudades</button><button data-p="x" style="margin-left:auto">✕</button></div><div class="cont" id="cont"></div></div></div></div>
<script>
const IND = __IND__;
let D = null, D22 = null, D10 = null, RES = null, pest = "sel", orden = {};
const PAL_MALO = ["#fff5eb","#fdd0a2","#fd8d3c","#d94801","#7f2704"], PAL_BUENO = ["#7f2704","#d94801","#fd8d3c","#fdd0a2","#fff5eb"],
      PAL_NEUTRO = ["#f2f0f7","#cbc9e2","#9e9ac8","#756bb1","#54278f"];
const map = L.map("map", {preferCanvas: true}).setView([-28.8, -58.0], 7);
map.createPane("ctx"); map.getPane("ctx").style.zIndex = 450; map.getPane("ctx").style.pointerEvents = "none";
map.createPane("nom"); map.getPane("nom").style.zIndex = 460; map.getPane("nom").style.pointerEvents = "none";
map.createPane("pun"); map.getPane("pun").style.zIndex = 470;
const base = {
  "Claro (CARTO)": L.tileLayer("https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png", {attribution: "&copy; OpenStreetMap, &copy; CARTO", maxZoom: 19}),
  "Calles (OpenStreetMap)": L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {attribution: "&copy; OpenStreetMap", maxZoom: 19}),
  "Satelite (Esri)": L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", {attribution: "Esri, Maxar", maxZoom: 19})};
base["Claro (CARTO)"].addTo(map);
const capasCtx = {};
const ctrl = L.control.layers(base, {}, {collapsed: true}).addTo(map);
fetch("contexto.json").then(r => r.json()).then(C => {
  const r = L.canvas({pane: "ctx"});
  const add = (n, l, on) => { capasCtx[n] = l; ctrl.addOverlay(l, n); if (on) l.addTo(map); };
  add("Rios y lagunas", L.layerGroup([
    L.geoJSON(C.lagos, {pane: "ctx", renderer: r, style: {color: "#3f7fb5", weight: .6, fillColor: "#8fc1e3", fillOpacity: .9}}),
    L.geoJSON(C.rios, {pane: "ctx", renderer: r, style: {color: "#2f6fa8", weight: 1.6}})]), true);
  add("Rutas", L.geoJSON(C.rutas, {pane: "ctx", renderer: r, style: f => ({color: "#333", weight: f.properties.t === 1 ? 1.8 : .9})}), true);
  const calles = L.geoJSON(C.calles, {pane: "ctx", renderer: r, style: f => ({color: "#222", weight: f.properties.p ? 1.1 : .35, opacity: .8})});
  const nombres = L.layerGroup(C.lugares.map(l => L.marker([l.y, l.x], {pane: "nom", interactive: false,
    icon: L.divIcon({className: "", html: "", iconSize: [0, 0]})}).bindTooltip(l.n, {permanent: true, direction: "center", className: "lug", pane: "nom"})));
  add("Nombres de localidades", nombres, true);
  const zoomCtx = () => { const z = map.getZoom();
    if (z >= 12) calles.addTo(map); else map.removeLayer(calles);
    nombres.eachLayer(m => { const p = C.lugares.find(l => l.n === m.getTooltip().getContent()).p;
      if (z >= 10 || (z >= 8 && p >= 5000) || p >= 20000) m.openTooltip(); else m.closeTooltip(); }); };
  map.on("zoomend", zoomCtx); zoomCtx();
});
fetch("puntos.json").then(r => r.json()).then(P => {
  const r = L.canvas({pane: "pun"});
  const cm = (p, o) => L.circleMarker([p.y, p.x], Object.assign({pane: "pun", renderer: r, weight: 1, color: "#fff", fillOpacity: .95}, o));
  ctrl.addOverlay(L.layerGroup(P.escuelas.filter(e => e.p).map(e => cm(e, {radius: 4.5, fillColor: "#1f78b4"})
    .bindPopup(`<b>${e.n}</b><br>${e.nv} - ${e.s}`))), "<span style='color:#1f78b4'>●</span> Escuelas primarias");
  ctrl.addOverlay(L.layerGroup(P.escuelas.filter(e => e.e).map(e => cm(e, {radius: 4.5, fillColor: "#6a3d9a"})
    .bindPopup(`<b>${e.n}</b><br>${e.nv} - ${e.s}`))), "<span style='color:#6a3d9a'>●</span> Escuelas secundarias");
  ctrl.addOverlay(L.layerGroup(P.salud.map(e => cm(e, {radius: e.t === "hospital" ? 7 : 4.5, fillColor: "#e31a1c"})
    .bindPopup(`<b>${e.n}</b><br>${e.t}`))), "<span style='color:#e31a1c'>●</span> Salud publica");
  const RAD = {a: 2.5, b: 4, c: 6, d: 8, e: 10}, TR = {a: "1 a 9", b: "10 a 49", c: "50 a 199", d: "200 a 499", e: "500 o mas"};
  ctrl.addOverlay(L.layerGroup(P.empresas.map(e => cm(e, {radius: RAD[e.t], fillColor: "#33a02c", color: "#1b5e20", weight: .5, fillOpacity: .6})
    .bindPopup(`<b>Empresa formal</b><br>${e.a}<br>Empleados: ${TR[e.t]}<br><span style="font-size:11px;color:#666">CEP XXI 2022, ubicacion aproximada</span>`))),
    "<span style='color:#33a02c'>●</span> Empresas formales (CEP XXI)");
});
const selT = document.getElementById("tema"), selA = document.getElementById("anio"), selI = document.getElementById("ind"), selD = document.getElementById("dep"), selL = document.getElementById("loc"),
      chN = document.getElementById("nums");
const TEMAS = {"Poblacion": "Población", "Hogares y vivienda": "Hogares y vivienda", "Educacion": "Educación", "Trabajo": "Trabajo",
  "Salud y proteccion": "Salud y protección", "Migracion": "Migración", "Economia": "Economía", "Territorio": "Territorio y riesgo hídrico",
  "Tipologias": "Tipologías y segregación"};
const disp = () => IND.filter(x => selA.value === "10" ? x[4] !== "22" : x[4] !== "10");
function temas() {
  const prev = selT.value; selT.length = 0;
  [...new Set(disp().map(x => x[3]))].forEach(g => selT.add(new Option(TEMAS[g] || g, g)));
  selT.value = [...selT.options].some(o => o.value === prev) ? prev : "Hogares y vivienda";
}
function opciones() {
  const prev = selI.value; temas(); llenarInd(prev);
}
function llenarInd(prev) {
  selI.length = 0;
  disp().filter(x => x[3] === selT.value).forEach(([k, n]) => selI.add(new Option(n, k)));
  if ([...selI.options].some(o => o.value === prev)) selI.value = prev;
}
selT.onchange = () => { llenarInd(); dibujar(); };
const CATCOL = ["#1a9850", "#91cf60", "#fee08b", "#fc8d59", "#d73027", "#7f0000", "#4575b4", "#999999"];
const CATORD = {"categoria": ["NBI alto, lejos de salud y de secundaria", "NBI alto, lejos de salud", "NBI alto, lejos de secundaria", "NBI alto, con oferta cerca", "resto"],
  "lisa": ["alto-alto (bolson)", "alto rodeado de bajo", "bajo rodeado de alto", "bajo-bajo", "no significativo"],
  "eco_cat": ["NBI alto y poco empleo formal cerca", "NBI alto", "poco empleo formal cerca", "resto"],
  "zona": ["Centro", "Norte", "Noreste", "Este", "Sudeste", "Sur", "Sudoeste", "Oeste", "Noroeste"]};
const CATCOLS = {"categoria": ["#67000d", "#cb181d", "#fb6a4a", "#fcbba1", "#f0f0f0"],
  "lisa": ["#b2182b", "#f4a582", "#92c5de", "#2166ac", "#f0f0f0"], "eco_cat": ["#67000d", "#ef3b2c", "#fdae6b", "#f0f0f0"],
  "zona": ["#525252", "#1f78b4", "#a6cee3", "#33a02c", "#b2df8a", "#e31a1c", "#fb9a99", "#ff7f00", "#cab2d6"]};
let cats = [];
const esCat = () => IND.find(x => x[0] === selI.value)[2] === "cat";
let cortes = [], capa = null, ley = null;
const UNIDAD = k => { const n = IND.find(x => x[0] === k)[1];
  if (n.includes("(%") || n.includes("%)")) return " %"; if (n.includes("hab/km2")) return " hab/km²";
  if (n.startsWith("Km")) return " km"; if (n.includes("cada 100 hab")) return " c/100 hab."; if (n.includes("cada 1.000")) return " c/1.000 hab.";
  if (n.includes("(m,") || n.includes("(m)")) return " m"; return ""; };
const fmt = v => v == null ? "-" : typeof v === "string" ? v : (Math.round(v * 10) / 10).toLocaleString("es-AR");
function quintiles(k) {
  const v = D.features.map(f => f.properties[k]).filter(x => x != null).sort((a, b) => a - b);
  const c = [0.2, 0.4, 0.6, 0.8].map(q => v[Math.floor(q * (v.length - 1))]);
  return [...new Set(c)].filter(x => x > v[0]);
}
function pal() { const m = IND.find(x => x[0] === selI.value)[2]; return m === true ? PAL_MALO : m === false ? PAL_BUENO : PAL_NEUTRO; }
function color(v) {
  if (v == null) return "#ffffff";
  if (esCat()) { const i = cats.indexOf(v); return (CATCOLS[selI.value] ? CATCOLS[selI.value][CATORD[selI.value].indexOf(v)] : CATCOL[i]) || "#cccccc"; }
  const p = pal(), n = cortes.length; let i = 0; while (i < n && v > cortes[i]) i++;
  return p[Math.round(i * (p.length - 1) / Math.max(n, 1))];
}
function ficha(p) {
  const an = selA.value === "10" ? "2010" : "2022";
  let h = `<div class="ficha"><b>Radio ${p.radio}</b> <span style="color:#888">censo ${an}</span><br>${p.loc}${p.mun ? " - Municipio " + p.mun : ""} - Dpto. ${p.dep}<table>`;
  h += `<tr><td>Poblacion</td><td>${fmt(p.pob)}</td></tr><tr><td>Hogares</td><td>${fmt(p.hog)}</td></tr>`;
  let g0 = "";
  IND.forEach(([k, n, m, g]) => { if (m === "cat" || !(k in p)) return; if (g !== g0) { h += `<tr><td colspan=2 style="padding-top:6px"><b>${g}</b></td></tr>`; g0 = g; }
    h += `<tr><td>${n}</td><td>${fmt(p[k])}${p[k] == null ? "" : UNIDAD(k)}</td></tr>`; });
  const tx = [["tipologia", "Tipologia"], ["zona_det", "Zona"], ["lisa", "Bolsones (LISA)"], ["categoria", "Oferta publica"], ["eco_cat", "Empleo y NBI"]];
  tx.forEach(([k, n]) => { if (p[k] && p[k] !== "resto" && p[k] !== "no significativo") h += `<tr><td colspan=2><b>${n}:</b> ${p[k]}</td></tr>`; });
  return h + "</table></div>";
}
function dibujar() {
  const k = selI.value;
  if (esCat()) { const vs = [...new Set(D.features.map(f => f.properties[k]).filter(x => x != null))];
    cats = CATORD[k] ? CATORD[k].filter(c => vs.includes(c)) : vs.sort(); }
  else cortes = quintiles(k);
  if (capa) map.removeLayer(capa);
  const filtro = f => (!selD.value || f.properties.dep === selD.value) && (!selL.value || f.properties.loc === selL.value);
  capa = L.geoJSON(D, {filter: filtro, style: f => ({fillColor: color(f.properties[k]), fillOpacity: .62, color: "#555", weight: .35}),
    onEachFeature: (f, l) => { l.bindPopup(ficha(f.properties), {maxWidth: 330, maxHeight: 340});
      l.bindTooltip(String(f.properties.radio).slice(-5), {permanent: true, direction: "center", className: "num"}); }}).addTo(map);
  numeros();
  if (ley) map.removeControl(ley);
  ley = L.control({position: "bottomright"});
  ley.onAdd = () => { const d = L.DomUtil.create("div", "leyenda"); const tit = "<b>" + IND.find(x => x[0] === k)[1] + "</b><br>";
    if (esCat()) { d.innerHTML = tit + cats.map(c => `<i style="background:${color(c)}"></i>${c}`).join("<br>"); return d; }
    const p = pal(), c = cortes, n = c.length, vmin = Math.min(...D.features.map(f => f.properties[k]).filter(x => x != null));
    const r = [], u = UNIDAD(k);
    for (let i = 0; i <= n; i++) r.push([(i === 0 ? fmt(vmin) + " a " + fmt(c[0]) : i === n ? "mas de " + fmt(c[n - 1]) : fmt(c[i - 1]) + " a " + fmt(c[i])) + u,
                                         p[Math.round(i * (p.length - 1) / Math.max(n, 1))]]);
    if (!n) r.splice(0, r.length, [fmt(vmin), p[0]]);
    d.innerHTML = tit + r.map(([t, col]) => `<i style="background:${col}"></i>${t}`).join("<br>") +
      `<div style="color:#888;margin-top:3px">Censo ${selA.value === "10" ? "2010" : "2022"} · quintiles de la provincia</div>`; return d; };
  ley.addTo(map);
  if (pest === "sel") panel();
}
function numeros() { if (!capa) return; const ver = chN.checked && map.getZoom() >= 13;
  capa.eachLayer(l => ver ? l.openTooltip() : l.closeTooltip()); }
map.on("zoomend", numeros); chN.onchange = numeros;
function encuadrar() { if (capa && capa.getLayers().length) map.fitBounds(capa.getBounds(), {padding: [10, 10]}); }
function cargarLocs() { selL.length = 1;
  if (selD.value) [...new Set(D.features.filter(f => f.properties.dep === selD.value).map(f => f.properties.loc))].sort().forEach(l => selL.add(new Option(l, l))); }
selI.onchange = dibujar;
selD.onchange = () => { cargarLocs(); dibujar(); encuadrar(); };
selL.onchange = () => { dibujar(); encuadrar(); };
selA.onchange = () => { const l = selL.value; opciones(); cambiarAnio().then(() => { cargarLocs(); if ([...selL.options].some(o => o.value === l)) selL.value = l; dibujar(); }); };
function cambiarAnio() {
  if (selA.value === "22") { D = D22; return Promise.resolve(); }
  if (D10) { D = D10; return Promise.resolve(); }
  return fetch("radios2010.json").then(r => r.json()).then(j => { D10 = D = j; });
}
// ---------------------------------------------------------------- panel de tablas
const pan = document.getElementById("panel"), cont = document.getElementById("cont");
document.getElementById("bTab").onclick = () => { pan.classList.toggle("abierto"); document.getElementById("bTab").classList.toggle("on"); panel(); setTimeout(() => map.invalidateSize(), 250); };
document.querySelectorAll("#panel .pest button").forEach(b => b.onclick = () => {
  if (b.dataset.p === "x") { pan.classList.remove("abierto"); document.getElementById("bTab").classList.remove("on"); setTimeout(() => map.invalidateSize(), 250); return; }
  pest = b.dataset.p; document.querySelectorAll("#panel .pest button").forEach(x => x.classList.toggle("on", x === b)); panel(); });
const PIE = `<div class="pie-tabla">Fuentes: INDEC (censos 2010 y 2022), CEP XXI, BCRA, Overture Maps, OpenStreetMap, REFES, Ministerio de Educacion.<br>
  Elaboracion: <b style="color:var(--azul);font-family:Georgia,serif">Lic. Santiago Martínez Soler</b></div>`;
function filasFicha(o, g0) { let h = g0 ? `<tr class="g"><td colspan=2>${g0}</td></tr>` : "", ga = g0;
  Object.entries(o).forEach(([k, v]) => { const m = k.match(/^(Migracion|Escuelas|Salud): (.*)$/);
    if (m && m[1] !== ga) { h += `<tr class="g"><td colspan=2>${m[1] === "Migracion" ? "Migración" : m[1]}</td></tr>`; ga = m[1]; }
    h += `<tr><td>${m ? m[2] : k}</td><td>${fmt(v)}</td></tr>`; }); return h; }
function panel() {
  if (!pan.classList.contains("abierto") || !RES) return;
  if (pest === "sel") {
    let h = "";
    if (selL.value && RES.loc[selL.value]) h += `<h3>${selL.value}</h3><p class="ayuda">Ciudad: pobreza estructural, segregacion, expansion, riesgo y migracion de su municipio.</p><table class="t ficha-t">${filasFicha(RES.loc[selL.value], "Ciudad")}</table><br>`;
    if (selD.value && RES.dep[selD.value]) h += `<h3>Departamento ${selD.value}</h3><table class="t ficha-t">${filasFicha(RES.dep[selD.value], "Economía")}</table>`;
    if (!h) h = `<h3>Elegí un departamento o una ciudad</h3><p class="ayuda">Arriba, en los selectores. Acá aparece su ficha; en las otras pestañas, la comparación entre todos los departamentos y las 44 ciudades. Tocá un encabezado para ordenar.</p>`;
    cont.innerHTML = h + PIE; return;
  }
  const T = RES.tablas[pest], o = orden[pest] || {c: 0, d: 1};
  const filas = [...T.filas].sort((a, b) => { const x = a[o.c], y = b[o.c];
    if (x == null) return 1; if (y == null) return -1; return (typeof x === "string" ? x.localeCompare(y) : x - y) * o.d; });
  const mx = T.cols.map((_, j) => Math.max(...T.filas.map(f => typeof f[j] === "number" ? f[j] : 0)));
  const marca = pest === "Departamentos" ? selD.value : selL.value;
  let h = `<h3>${pest === "Departamentos" ? "Los 25 departamentos" : "Las 44 ciudades"}</h3><p class="ayuda">Tocá un encabezado para ordenar; tocá una fila para verla en el mapa.</p><table class="t"><tr>` +
    T.cols.map((c, j) => `<th data-j="${j}">${c} <span class="fl">${o.c === j ? (o.d > 0 ? "▲" : "▼") : ""}</span></th>`).join("") + "</tr>";
  filas.forEach(f => { h += `<tr data-n="${f[0]}" data-d="${f[1]}" class="${f[0] === marca ? "sel" : ""}">` + f.map((v, j) => {
    const bar = j > 0 && typeof v === "number" && mx[j] > 0 && T.cols[j].includes("%") ? `<span class="barra" style="width:${Math.round(22 * v / mx[j])}px"></span>` : "";
    return `<td>${fmt(v)}${bar}</td>`; }).join("") + "</tr>"; });
  cont.innerHTML = h + "</table>" + PIE;
  cont.querySelectorAll("th").forEach(th => th.onclick = () => { const j = +th.dataset.j;
    orden[pest] = {c: j, d: o.c === j ? -o.d : (j === 0 ? 1 : -1)}; panel(); });
  cont.querySelectorAll("tr[data-n]").forEach(tr => tr.onclick = () => {
    if (pest === "Departamentos") { selD.value = tr.dataset.n; cargarLocs(); }
    else { selD.value = tr.dataset.d; cargarLocs(); selL.value = tr.dataset.n; }
    dibujar(); encuadrar(); panel(); });
}
opciones();
Promise.all([fetch("radios.json").then(r => r.json()), fetch("resumen.json").then(r => r.json())]).then(([j, r]) => { D22 = D = j; RES = r;
  [...new Set(D.features.map(f => f.properties.dep))].sort().forEach(d => selD.add(new Option(d, d)));
  dibujar(); });
</script></body></html>"""
A10 = {"dens", "men14", "may65", "crec_pob", "crec_hog", "nbi", "hac", "agua", "cloaca", "compu", "sec", "desoc", "inac", "inac2554", "lisa", "zona"}
S10 = {"crec_pob", "crec_hog"}
html = html.replace("__IND__", json.dumps([[k, n, m, g_, "10" if k in S10 else "ambos" if k in A10 else "22"] for g_, k, n, m in IND], ensure_ascii=False))
os.makedirs("docs/visor", exist_ok=True)
open("docs/visor/radios.json", "w", encoding="utf-8").write(json.dumps(gj, separators=(",", ":"), ensure_ascii=False))
open("docs/visor/radios2010.json", "w", encoding="utf-8").write(json.dumps(gj10, separators=(",", ":"), ensure_ascii=False, allow_nan=False))
open("docs/visor/puntos.json", "w", encoding="utf-8").write(json.dumps(PUN, separators=(",", ":"), ensure_ascii=False, allow_nan=False))
open("docs/visor/resumen.json", "w", encoding="utf-8").write(json.dumps(RES, separators=(",", ":"), ensure_ascii=False, allow_nan=False))
open("docs/visor/index.html", "w", encoding="utf-8").write(html)
print("radios:", len(G), "| docs/visor/index.html:", round(os.path.getsize("docs/visor/index.html") / 1e6, 1), "MB")
