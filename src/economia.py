# -*- coding: utf-8 -*-
"""Economia: empleo formal privado, empresas, comercios y servicios, depositos y prestamos, cruzados con el censo 2022.

Fuentes (colab/corrientes_7_economia_colab.py, en data/provincias/<prov>/economia/):
- CEP XXI (Ministerio de Economia): establecimientos productivos formales del sector privado con coordenadas
  (redondeadas a unos 100 m), actividad y tramo de empleo (1-9, 10-49, 50-199, 200-499, 500+), anio 2022; y empleo
  y establecimientos por departamento y actividad. El empleo de cada establecimiento se estima con el punto medio de su
  tramo, ajustado para que la suma de cada departamento coincida con el total oficial del CEP XXI.
- BCRA: prestamos y depositos del sector privado no financiero por departamento y localidad de la sucursal (cuadro
  XVII-3), al 31 de diciembre de 2010 y 2022 y al ultimo trimestre disponible. Como estan en pesos corrientes, se
  comparan como indice por habitante (provincia = 100).
- Overture Maps: comercios y servicios (lugares con confianza de 0,5 o mas).
Indicadores por radio: empleo formal privado dentro de 1,5 km del radio cada 100 habitantes de 18 a 64; comercios y
servicios cada 1.000 habitantes.

Uso: python src/economia.py
Salidas: salidas/provincias/<prov>/Economia_departamentos.csv, Economia_radios_2022.csv
         atlas/<departamento>/Economia_<departamento>.pdf
"""
import os, sys, re, glob, unicodedata, warnings
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.backends.backend_pdf import PdfPages
from scipy.spatial import cKDTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import areas
from config import MUNICIPIOS
from capas_osm import fondo
warnings.filterwarnings("ignore")

PROV = 18
CRS = "EPSG:22185"
E = f"data/provincias/{PROV}/economia"
S = f"salidas/provincias/{PROV}"
norm = lambda s: re.sub(r"[^a-z0-9 ]", "", unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()).strip()
NOMDPTO = {v["dpto"]: (k, v["nombre"]) for k, v in MUNICIPIOS.items() if not v.get("provincia_entera") and v.get("prov") == PROV}

# ---------------------------------------------------------------- censo 2022 por radio
R = pd.read_csv("salidas/goya/radios2022.csv")
R = R[R.prov == PROV].merge(pd.read_csv(f"{S}/social_radios2022.csv").drop(columns=["pob", "hogares", "p65m", "h_nbi"]), on="radio", how="left")
G = gpd.read_file(f"data/provincias/{PROV}/cartografia/radios2022_ctes.shp").to_crs(CRS)
G["radio"] = pd.to_numeric(G.LINK, errors="coerce")
G = G[["radio", "geometry"]].merge(R[["radio", "dpto", "pob", "hogares", "p18_64", "ocupados", "asalariados", "asal_informal",
                                      "h_of_nbi_tot"]], on="radio")

# ---------------------------------------------------------------- CEP XXI
est = pd.read_csv(f"{E}/cep_distribucion_establecimientos_productivos_sexo.csv")
est = est[est.anio == est.anio.max()]
MEDIO = {"a": 4, "b": 25, "c": 100, "d": 300, "e": 700}
est["emp"] = est.empleo.str[0].map(MEDIO).astype(float)
dep_cep = pd.read_csv(f"{E}/cep_Datos_por_departamento_y_actividad.csv")
dep_cep = dep_cep[dep_cep.anio == dep_cep.anio.max()]
dep_cep["dpto"] = dep_cep.in_departamentos.astype(int)
of = dep_cep.groupby("dpto").agg(empleo_cep=("Empleo", "sum"), establecimientos_cep=("Establecimientos", "sum"),
                                 exportadoras=("empresas_exportadoras", "sum"))
aj = (of.empleo_cep / est.groupby("in_departamentos").emp.sum()).replace([np.inf], np.nan).fillna(1)
est["emp"] = est.emp * est.in_departamentos.map(aj).fillna(1)
act = pd.read_csv(f"{E}/cep_actividades_establecimientos.csv")
est = est.merge(act[["clae6", "letra", "letra_desc"]], on="clae6", how="left")
EST = gpd.GeoDataFrame(est, geometry=gpd.points_from_xy(est.lon, est.lat), crs=4326).to_crs(CRS)
print("establecimientos", int(EST.anio.max()), ":", len(EST), "| empleo estimado:", int(EST.emp.sum()), "| oficial:", int(of.empleo_cep.sum()))

# ---------------------------------------------------------------- comercios y servicios (Overture)
pl = pd.read_csv(f"{E}/places_corrientes.csv.gz")
pl = pl[pl.confianza >= 0.5]
PL = gpd.GeoDataFrame(pl, geometry=gpd.points_from_xy(pl.lon, pl.lat), crs=4326).to_crs(CRS)

# ---------------------------------------------------------------- por radio
cen = G.geometry.representative_point()
xy = np.c_[cen.x, cen.y]
t_est = cKDTree(np.c_[EST.geometry.x, EST.geometry.y])
emp = EST.emp.to_numpy()
G["empleo_1500m"] = [emp[i].sum() for i in t_est.query_ball_point(xy, 1500)]
dentro = gpd.sjoin(EST[["emp", "geometry"]], G[["radio", "geometry"]], predicate="within")
G["empleo_en_radio"] = G.radio.map(dentro.groupby("radio").emp.sum()).fillna(0)
G["establecimientos"] = G.radio.map(dentro.groupby("radio").size()).fillna(0)
pj = gpd.sjoin(PL[["geometry"]], G[["radio", "geometry"]], predicate="within")
G["comercios"] = G.radio.map(pj.groupby("radio").size()).fillna(0)
t_pl = cKDTree(np.c_[PL.geometry.x, PL.geometry.y])
G["comercios_1km"] = [len(i) for i in t_pl.query_ball_point(xy, 1000)]
# poblacion de 18 a 64 en el mismo radio de 1,5 km (para que el indicador sea empleos cerca / personas cerca)
p1864 = G.p18_64.fillna(0).to_numpy()
G["p18_64_1500m"] = [p1864[i].sum() for i in cKDTree(xy).query_ball_point(xy, 1500)]
G["empleo_cercano_100"] = 100 * G.empleo_1500m / G.p18_64_1500m.replace(0, np.nan)
G["comercios_1000hab"] = 1000 * G.comercios / G.pob.replace(0, np.nan)
G["pct_nbi"] = 100 * G.h_of_nbi_tot / G.hogares.replace(0, np.nan)
G.drop(columns="geometry").round(2).to_csv(f"{S}/Economia_radios_2022.csv", index=False)

# ---------------------------------------------------------------- BCRA por departamento
def bcra(archivo, fecha_fin):
    x = pd.read_excel(archivo, sheet_name="Datos", header=None).iloc[16:]
    filas, prov, dep = [], None, None
    for _, r in x.iterrows():
        c0, c1, c2 = (str(r[k]).strip() if pd.notna(r[k]) else "" for k in (0, 1, 2))
        if c0: prov = c0; dep = None
        elif c1: dep = c1
        if r[4] != 0 or int(r[3]) // 10000 != fecha_fin // 10000:
            continue
        filas.append(dict(prov=prov, dep=dep if not c0 else None, loc=c2 or None, fecha=int(r[3]),
                          prestamos=float(r[9]) if pd.notna(r[9]) else np.nan, depositos=float(r[10]) if pd.notna(r[10]) else np.nan))
    d = pd.DataFrame(filas)
    d = d[d.prov.map(norm) == "corrientes"]
    d = d[d.fecha == d[d.depositos > 0].fecha.max()]      # el ultimo trimestre con datos publicados
    tot = d[d.dep.isna() & d["loc"].isna()][["prestamos", "depositos"]].sum()      # fila de la provincia (incluye no publicables)
    return d[d.dep.notna() & d["loc"].isna()].groupby("dep")[["prestamos", "depositos"]].sum(), d.fecha.max(), tot

DEPT = pd.read_csv(f"data/provincias/{PROV}/departamentos.csv")
pob = R.groupby("dpto").pob.sum()
T = pd.DataFrame({"departamento": DEPT.set_index("dpto").departamento})
T["poblacion_2022"] = pob
T = T.join(of)
cen22 = R.groupby("dpto")[["p18_64", "ocupados", "asalariados", "asal_informal"]].sum()
T["empleo_privado_registrado_cada_100_hab_18_64"] = 100 * T.empleo_cep / cen22.p18_64
T["censo_asalariados_con_aportes_cada_100_hab_18_64"] = 100 * (cen22.asalariados - cen22.asal_informal) / cen22.p18_64
T["censo_pct_asalariados_sin_aportes"] = 100 * cen22.asal_informal / cen22.asalariados
FECHAS = {}
pob10 = pd.read_csv(f"{S}/radios2010_completo.csv").groupby("dpto").pob.sum()
for anio, arch in [(2010, "bcra_Loc2010.xls"), (2022, "bcra_Loc2022.xls")] + \
        [(int(re.findall(r"\d{4}", f)[0]), os.path.basename(f)) for f in glob.glob(f"{E}/bcra_Loc20*.xls") if int(re.findall(r"\d{4}", f)[0]) > 2022]:
    try:
        b, fecha, tot = bcra(f"{E}/{arch}", anio * 10000 + 1231)
    except Exception as e:
        print("BCRA", anio, "no se pudo leer:", type(e).__name__); continue
    m = {norm(n): d for d, n in zip(DEPT.dpto, DEPT.departamento)}
    b.index = [m.get(norm(i).replace("gral ", "general "), m.get(norm(i))) for i in b.index]
    b = b[b.index.notna()]
    p = pob10 if anio == 2010 else pob
    for c in ["depositos", "prestamos"]:
        porhab = b[c] / p.reindex(b.index)
        prov_ph = tot[c] / p.sum()
        T[f"{c}_por_hab_indice_{anio}"] = (100 * porhab / prov_ph).reindex(T.index)
    print("BCRA", anio, "fecha", fecha, "departamentos publicados:", len(b))
    FECHAS[anio] = fecha
pd_ = gpd.sjoin(PL[["geometry"]], G[["dpto", "geometry"]], predicate="within").groupby("dpto").size()
T["comercios_servicios_cada_1000_hab"] = 1000 * pd_.reindex(T.index) / T.poblacion_2022
top = (EST.groupby(["in_departamentos", "letra_desc"]).emp.sum().reset_index().sort_values("emp", ascending=False)
       .groupby("in_departamentos").head(1).set_index("in_departamentos").letra_desc.str.capitalize())
T["rama_con_mas_empleo_formal"] = top
T.index.name = "dpto"
T.round(1).to_csv(f"{S}/Economia_departamentos.csv")
print(T[["departamento", "empleo_privado_registrado_cada_100_hab_18_64", "censo_pct_asalariados_sin_aportes",
         "depositos_por_hab_indice_2022", "comercios_servicios_cada_1000_hab"]].round(1).sort_values(
    "empleo_privado_registrado_cada_100_hab_18_64", ascending=False).to_string())

# ---------------------------------------------------------------- atlas economico por departamento
AU = areas.tabla(); AU = AU[AU.mapa]
fmt = lambda v: "-" if pd.isna(v) else f"{v:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")
fmti = lambda v: "-" if pd.isna(v) else f"{v:,.0f}".replace(",", ".")


def mapa(pdf, g, col, tit, sub, cortes, cmap, unidad, caja, escala, extra=None, etiquetas=None):
    fig = plt.figure(figsize=(8.27, 11.69)); ax = fig.add_axes([0.04, 0.11, 0.92, 0.78])
    v = g[col]; n = len(cortes) + 1; cm = plt.get_cmap(cmap); cols = [cm(0.15 + 0.8 * i / (n - 1)) for i in range(n)]
    k = np.searchsorted(cortes, v.fillna(-1e9).to_numpy(), side="right")
    from matplotlib.colors import to_rgba
    g.plot(ax=ax, color=[to_rgba(cols[i]) if np.isfinite(x) else to_rgba("#dddddd") for i, x in zip(k, v)], edgecolor="#777", linewidth=0.25, zorder=2)
    if extra is not None:
        extra(ax)
    try:
        fondo(ax, escala, caja)
    except Exception:
        pass
    ax.set_xlim(caja[0], caja[2]); ax.set_ylim(caja[1], caja[3]); ax.set_aspect("equal"); ax.set_axis_off()
    fig.text(0.5, 0.955, tit, ha="center", fontsize=13.5, weight="bold"); fig.text(0.5, 0.932, sub, ha="center", fontsize=9, color="#444")
    vmin = np.nanmin(v) if v.notna().any() else 0
    et = etiquetas or [f"{fmt(vmin)} a {fmt(cortes[0])}"] + [f"{fmt(a)} a {fmt(b)}" for a, b in zip(cortes[:-1], cortes[1:])] + [f"mas de {fmt(cortes[-1])}"]
    fig.legend(handles=[Patch(color=c, label=e) for c, e in zip(cols, et)], loc="lower center", ncol=3, fontsize=8.5, frameon=False,
               bbox_to_anchor=(0.5, 0.045), title=unidad, title_fontsize=9)
    fig.text(0.05, 0.015, "Fuentes: CEP XXI (empresas formales privadas 2022), Overture Maps (comercios y servicios), INDEC censo 2022, "
             "BCRA. Calles: OpenStreetMap.", fontsize=6.2, color="#555")
    pdf.savefig(fig, dpi=130 if escala == "departamento" else "figure"); plt.close(fig)


def pagina_tabla(pdf, d, nom):
    r = T.loc[d]; pr = T.sum(numeric_only=True)
    fig = plt.figure(figsize=(8.27, 11.69))
    fig.text(0.07, 0.95, f"Economia - Departamento {nom}", fontsize=16, weight="bold")
    prov_emp = 100 * T.empleo_cep.sum() / cen22.p18_64.sum()
    prov_cen = 100 * (cen22.asalariados.sum() - cen22.asal_informal.sum()) / cen22.p18_64.sum()
    filas = [("Empleo privado registrado (CEP XXI, 2022)", fmti(r.empleo_cep), fmti(T.empleo_cep.sum())),
             ("  cada 100 habitantes de 18 a 64", fmt(r.empleo_privado_registrado_cada_100_hab_18_64), fmt(prov_emp)),
             ("Empresas formales (establecimientos)", fmti(r.establecimientos_cep), fmti(T.establecimientos_cep.sum())),
             ("Empresas exportadoras", fmti(r.exportadoras), fmti(T.exportadoras.sum())),
             ("Rama con mas empleo formal", str(r.rama_con_mas_empleo_formal).split(";")[0][:40], ""),
             ("Censo: asalariados con aportes cada 100 de 18 a 64", fmt(r.censo_asalariados_con_aportes_cada_100_hab_18_64), fmt(prov_cen)),
             ("Censo: asalariados sin aportes (%)", fmt(r.censo_pct_asalariados_sin_aportes), fmt(100 * cen22.asal_informal.sum() / cen22.asalariados.sum())),
             ("Comercios y servicios cada 1.000 habitantes", fmt(r.comercios_servicios_cada_1000_hab), fmt(1000 * pd_.sum() / pob.sum()))]
    for c in [x for x in T.columns if x.startswith("depositos_por_hab_indice_") or x.startswith("prestamos_por_hab_indice_")]:
        q = str(FECHAS.get(int(c[-4:]), ""))
        cuando = c[-4:] if q.endswith("1231") or not q else f"{q[6:8]}/{q[4:6]}/{q[:4]}"
        filas.append((("Depositos" if c.startswith("dep") else "Prestamos") + f" privados por habitante, {cuando} (provincia = 100)",
                      fmt(r[c]) if pd.notna(r[c]) else "no publicado", "100"))
    y = 0.86
    fig.text(0.07, y + 0.03, "", fontsize=9)
    fig.text(0.62, y + 0.02, "Departamento", fontsize=9, weight="bold", ha="center"); fig.text(0.85, y + 0.02, "Provincia", fontsize=9, weight="bold", ha="center")
    for a, b, c in filas:
        fig.text(0.07, y, a, fontsize=9); fig.text(0.62, y, b, fontsize=9, ha="center"); fig.text(0.85, y, c, fontsize=9, ha="center"); y -= 0.035
    # ramas del empleo formal del departamento
    ram = EST[EST.in_departamentos == d].groupby("letra_desc").emp.sum().sort_values(ascending=True).tail(8)
    if len(ram):
        ax = fig.add_axes([0.46, 0.085, 0.46, 0.25])
        ax.barh([s.capitalize()[:45] for s in ram.index], ram.values, color="#3182bd")
        ax.set_title("Empleo privado registrado por rama (estimado)", fontsize=9.5); ax.tick_params(labelsize=7.5)
        for s in ["top", "right"]: ax.spines[s].set_visible(False)
    nota = ("El empleo del CEP XXI es el asalariado registrado del sector privado, por el domicilio del establecimiento; no incluye "
            "empleo publico, monotributistas ni cuentapropistas. El censo cuenta a las personas por donde viven. Depositos y prestamos: "
            "sucursales bancarias del departamento (BCRA); sin sucursal, sin dato.")
    fig.text(0.07, 0.035, "\n".join(__import__("textwrap").wrap(nota, 150)), fontsize=6.5, color="#555")
    pdf.savefig(fig); plt.close(fig)


for d, (slug, nom) in sorted(NOMDPTO.items()):
    if d not in T.index or not os.path.isdir(f"atlas/{slug}"):
        continue
    gd = G[G.dpto == d]
    with PdfPages(f"atlas/{slug}/Economia_{nom.replace(' ', '_')}.pdf") as pdf:
        pagina_tabla(pdf, d, nom)
        x0, y0, x1, y1 = gd.total_bounds; pad = 0.03 * max(x1 - x0, y1 - y0)
        caja = (x0 - pad, y0 - pad, x1 + pad, y1 + pad)
        ed = EST[EST.in_departamentos == d]
        def puntos(ax, ed=ed):
            ax.scatter(ed.geometry.x, ed.geometry.y, s=np.clip(ed.emp, 2, 120) / 3, c="#3f007d", alpha=0.5, linewidths=0, zorder=6)
        mapa(pdf, gd, "empleo_cercano_100", "Empleo formal privado cercano", f"Departamento {nom} - empleos a menos de 1,5 km cada 100 habitantes de 18 a 64 (puntos: empresas)",
             [2, 5, 10, 20, 40], "YlOrBr", "empleos cada 100 habitantes", caja, "departamento", puntos)
        for _, a in AU[AU.dpto == d].sort_values("pob", ascending=False).iterrows():
            areas.AREA = int(a.codloc); areas.radios_2022.cache_clear(); areas.poligono.cache_clear()
            g = gd[gd.radio.isin(areas.radios_2022())]
            if g.empty:
                continue
            xb0, yb0, xb1, yb1 = g[g.area < 3e6].total_bounds if (g.area < 3e6).any() else g.total_bounds
            cj = (xb0 - 400, yb0 - 400, xb1 + 400, yb1 + 400)
            ec = EST.cx[cj[0]:cj[2], cj[1]:cj[3]]
            def p2(ax, ec=ec):
                ax.scatter(ec.geometry.x, ec.geometry.y, s=np.clip(ec.emp, 3, 150) / 2.5, c="#3f007d", alpha=0.55, linewidths=0, zorder=6)
            mapa(pdf, g, "empleo_cercano_100", f"{a.localidad}: empleo formal privado cercano",
                 "empleos a menos de 1,5 km cada 100 habitantes de 18 a 64 (puntos: empresas formales, tamano segun empleo)",
                 [5, 10, 20, 40, 80], "YlOrBr", "empleos cada 100 habitantes", cj, "ciudad", p2)
            mapa(pdf, g, "comercios_1000hab", f"{a.localidad}: comercios y servicios", "lugares registrados cada 1.000 habitantes del radio",
                 [5, 10, 20, 50, 100], "Purples", "cada 1.000 habitantes", cj, "ciudad")
            q = g.copy()
            nbi_c = 100 * q.h_of_nbi_tot.sum() / q.hogares.sum()
            emp_c = 100 * q.empleo_1500m.sum() / q.p18_64_1500m.sum()
            alto = (q.pct_nbi >= max(1.5 * nbi_c, 10)) & (q.hogares >= 20)
            bajo = q.empleo_cercano_100 < 0.5 * q.empleo_cercano_100.median()
            q["cat"] = np.select([alto & bajo, alto, bajo], [3, 2, 1], 0)
            mapa(pdf, q, "cat", f"{a.localidad}: hogares con NBI y empleo formal cercano",
                 "rojo oscuro: NBI alto y menos de la mitad del empleo cercano tipico de la ciudad",
                 [0.5, 1.5, 2.5], "Reds", "tipo de radio", cj, "ciudad",
                 etiquetas=["resto", "poco empleo formal cerca", "NBI alto", "NBI alto y poco empleo cerca"])
    print(nom, "listo", flush=True)
