"""Planos de anegamiento previsible por escenario de lluvia y río.

1. Lluvia local diaria: estación del SMN (Reconquista Aero para Goya, Corrientes Aero para Capital, vía GHCN) donde hay
   dato; donde no, ERA5 corregido por "mapeo de cuantiles" contra esa estación (así los temporales no quedan aplastados).
   Los milímetros de los boletines municipales / noticias reemplazan al resto cuando el evento los informa.
2. Eventos observados (solo desde que cada barrio tiene gente):
   - Goya: boletines municipales (barrios nombrados con anegamientos, 2018-2026) + fotos satelitales (agua en calles y
     lotes fuera de lagunas, o crecida, 1984-2026).
   - Capital: noticias oficiales (barrios nombrados, 2018-2026) + radar/ópticas (escaso).
3. Por barrio y escenario: en qué proporción de los eventos de ese escenario el barrio se anegó.
   Escenarios: lluvia fuerte (80+ mm) con río bajo; lluvia fuerte con río alto; temporal (150+ mm); creciente sin lluvia.
4. Contexto: altura del terreno (DEM) relativa a la mediana de la ciudad, y lado este de la RN12 (Goya).
Uso: python src/inundaciones_escenarios_planos.py [goya|corrientes]
"""
import sys, io, json, zipfile, re, numpy as np, pandas as pd, geopandas as gpd, rasterio, rasterio.mask
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
CIUDAD = sys.argv[1] if len(sys.argv) > 1 else "goya"
S = "salidas/provincias/18/inundaciones"
EST = {"goya": "AR000087270", "corrientes": "ARM00087166"}[CIUDAD]
CODLOC = {"goya": 18070020, "corrientes": 18021020}[CIUDAD]
z = zipfile.ZipFile(f"data/provincias/18/inundaciones/optico_{CIUDAD}.zip"); O = f"optico_{CIUDAD}/"

# ---------- 1. lluvia local ----------
era = pd.read_csv(io.BytesIO(z.read(O + "lluvia_diaria_1980.csv"))); era.index = pd.to_datetime(era.time); era = era.precipitation_sum
est = pd.read_csv(f"data/provincias/18/lluvia_estaciones/lluvia_estaciones/{EST}.csv", parse_dates=["fecha"]).set_index("fecha").mm
est = est[~est.index.duplicated()]
comun = era.index.intersection(est.index)
q = np.linspace(0, 1, 201)
qe, qs = np.quantile(era[comun], q), np.quantile(est[comun], q)
def mapear(v): return np.interp(v, qe, qs)
loc = pd.Series(mapear(era.values), era.index)
loc.loc[est.index.intersection(loc.index)] = est.loc[est.index.intersection(loc.index)]
fuente = pd.Series("ERA5 corregido", loc.index); fuente.loc[est.index.intersection(loc.index)] = "estación SMN"
pd.DataFrame({"mm": loc.round(1), "fuente": fuente, "era5": era.round(1)}).to_csv(f"{S}/{CIUDAD}_lluvia_local.csv")
l3 = loc.rolling(3).sum(); l7 = loc.rolling(7).sum()
print(f"lluvia local: estación {EST} {len(comun)} días en común con ERA5; días de 100+ mm: ERA5 {int((era >= 100).sum())}, "
      f"local {int((loc >= 100).sum())}")

# río
rio = None
for n in [x for x in z.namelist() if re.search(r"rio_\d+_desde1960\.csv$", x)]:
    x = pd.read_csv(io.BytesIO(z.read(n)), header=None)
    x["dia"] = pd.to_datetime(x[0], utc=True, errors="coerce").dt.tz_convert("America/Argentina/Buenos_Aires").dt.tz_localize(None).dt.normalize()
    s = pd.to_numeric(x[x.columns[-2]], errors="coerce").groupby(x.dia).mean(); s = s[(s > -5) & (s < 20)]
    rio = s if rio is None else rio.combine_first(s)
def rio_en(d):
    w = rio[d - pd.Timedelta(days=3): d + pd.Timedelta(days=1)] if rio is not None else []
    return float(w.max()) if len(w) else np.nan

# ---------- 2. barrios y eventos ----------
if CIUDAD == "goya":
    Z = gpd.read_file(f"{S}/goya_barrios_vecinos_todos.gpkg")
    Z = pd.concat([Z[Z.barrio != "Los Chacales"], gpd.read_file(f"{S}/goya_barrios_vecinos.gpkg").query("barrio == 'Los Chacales'")]).reset_index(drop=True)
    LS = pd.read_csv(f"{S}/goya_barrios_poblado_desde.csv").set_index("barrio")
    P = pd.read_csv(f"{S}/goya_barrios_poblacion_todos.csv").set_index("barrio")
    def desde(b):
        if b == "Los Chacales": return 2005
        if b in LS.index and LS.loc[b, "nota"] == "creció desde campo": return LS.loc[b, "poblado_desde"]
        if b in LS.index and LS.loc[b, "nota"] == "ya urbanizado antes de 1990": return 1984
        if b in P.index and P.loc[b, "pob_2010"] < 30 and P.loc[b, "pob_2022"] >= 100: return 2015
        return 2010
else:
    import json as _j
    jj = _j.load(open("data/provincias/18/barrios/osm_barrios_18021.json")); els = jj.get("elements", jj) if isinstance(jj, dict) else jj
    pts = [(e["tags"]["name"], e.get("lon", e.get("center", {}).get("lon")), e.get("lat", e.get("center", {}).get("lat")))
           for e in els if e.get("tags", {}).get("name") and (e.get("lat") or e.get("center"))]
    G = gpd.GeoDataFrame({"barrio": [p[0] for p in pts]}, geometry=gpd.points_from_xy([p[1] for p in pts], [p[2] for p in pts]), crs=4326).to_crs(22185)
    G["barrio"] = G.barrio.str.replace(r"(?i)^barrio\s+", "", regex=True).str.strip()
    G = G.drop_duplicates("barrio")
    import os; os.environ["AREA"] = str(CODLOC); sys.path.insert(0, "src"); import areas
    R = gpd.read_file("data/provincias/18/cartografia/radios2022_ctes.shp").to_crs(22185)
    urb = R[pd.to_numeric(R.LINK, errors="coerce").isin(areas.radios_2022())].union_all()
    G = G[G.within(urb.buffer(300))]
    from shapely.ops import voronoi_diagram
    vor = gpd.GeoSeries(list(voronoi_diagram(G.union_all(), envelope=urb.buffer(1000)).geoms), crs=22185)
    Z = gpd.GeoDataFrame(geometry=vor).sjoin(G, how="inner").drop(columns="index_right")
    Z["geometry"] = [g.intersection(p.buffer(600)).intersection(urb.buffer(50)) for g, p in zip(Z.geometry, G.set_index("barrio").loc[Z.barrio].geometry)]
    Z = Z[~Z.geometry.is_empty].reset_index(drop=True)
    def desde(b): return 1984
Z = Z.to_crs(22185); Z["poblado_desde"] = [desde(b) for b in Z.barrio]
nombres = list(Z.barrio)

ev = []
if CIUDAD == "goya":
    # eventos de los boletines revisados uno por uno (data/provincias/18/boletines_goya/eventos_revisados.csv)
    B = pd.read_csv("data/provincias/18/boletines_goya/eventos_revisados.csv")
    rangos = []
    for r in B.itertuples():
        d0, d1 = pd.Timestamp(r.desde), pd.Timestamp(r.hasta); rangos.append((d0 - pd.Timedelta(days=2), d1))
        mm = r.lluvia_mm if pd.notna(r.lluvia_mm) else l3[d0 - pd.Timedelta(days=2): d0 + pd.Timedelta(days=3)].max()
        ev.append({"fuente": "boletín", "fecha": d0, "lluvia_mm": mm, "rio_m": rio_en(d0),
                   "anegados": {b for b in str(r.barrios_anegados).split(";") if b in nombres}, "observa": "barrios nombrados (revisado)"})
    X = pd.read_csv(f"{S}/goya_barrios_vecinos_todos_optico.csv"); X1 = pd.read_csv(f"{S}/goya_barrios_vecinos_optico.csv")
    X["Los Chacales_exceso"] = X.dia.map(X1.set_index("dia")["Los Chacales_exceso"])
    F = pd.read_csv(f"{S}/goya_optico_fotos.csv").set_index("dia")
    AL = pd.read_csv(f"{S}/goya_barrios_agua_vs_laguna.csv").groupby(["barrio", "dia"]).agua_a_mas_100m_ha.max()
    LAG = {"Laguna Bosco", "Cruz del Sur", "Ñapinda", "Francisco I", "Matadero"}
    # barrios que muestran agua aun en fotos sin lluvia ni río alto (bajo o laguna recurrente): exigen lluvia de 3 días
    _sec = X[X.dia.map(lambda d: d in F.index and F.loc[d, "lluvia_7d"] < 5 and (F.loc[d, "rio_m"] < 4.5 if F.loc[d, "rio_m"] == F.loc[d, "rio_m"] else True))]
    RECURRENTE = {b for b in nombres if f"{b}_exceso" in X.columns and (_sec[f"{b}_exceso"] >= 3).mean() > 0.03}
    print("barrios con agua recurrente sin lluvia:", sorted(RECURRENTE))
    # Revisión con el usuario: en Bartolomé Mitre y Costa de las Rosas (zonas altas) el agua de las fotos es el riacho y sus
    # bordes; en 100 Viviendas CGT y Leandro N. Alem es el canal de Chiappe y el terreno sin poblar lindero. Medido: casi
    # toda el agua satelital cae fuera de la zona construida (src/inundaciones_agua_en_construido.py). Por eso:
    #  - crecida: solo Puerto Boca, Puerto Goya y Santa Catalina (con familias asistidas por inundación en los boletines)
    #  - lluvia: solo cuenta si al menos 25% del agua cae sobre zona construida
    RIBERA = {"Puerto Boca", "Puerto Goya", "Santa Catalina"}
    AC = pd.read_csv(f"{S}/goya_fotos_agua_en_construido.csv").set_index(["dia", "barrio"]).pct_en_construido
    for r in X.itertuples(index=False):
        d = pd.Timestamp(r.dia)
        if any(a <= d <= b for a, b in rangos): continue      # ya cubierto por el boletín de ese evento
        mm = l3.get(d, np.nan); h = rio_en(d)
        if not ((mm >= 30) or (h >= 4.5)): continue
        rr = r._asdict() if hasattr(r, "_asdict") else dict(zip(X.columns, r))
        an = set()
        for b in nombres:
            v = X.loc[X.dia == r.dia, f"{b}_exceso"].iloc[0] if f"{b}_exceso" in X.columns else np.nan
            if not (v >= 3): continue
            if b in LAG:
                try:
                    if AL.loc[(b, r.dia)] < 0.5: continue
                except KeyError:
                    continue
            an.add(b)
        # revisión foto por foto (ver informe): reglas que salen de mirar cada caso
        #  - foto con 15 o más barrios marcados o con agua en la parte alta de la ciudad (4,5%+): bruma o defecto, se descarta
        #  - agua de crecida solo cuenta en barrios ribereños y con río de 4,5 m o más
        #  - agua de lluvia en el resto solo cuenta si llovió 30 mm o más en 3 días o 50 en la semana (si no, es un charco o bajo permanente)
        alta = F.loc[r.dia, "pct_ciudad_alta"] if r.dia in F.index else 0
        if len(an) >= 15 or alta >= 4.5: continue
        llu7 = l7.get(d, np.nan)
        an = {b for b in an if (b in RIBERA and h >= 4.5) or (b not in RIBERA and (mm >= 30 or (llu7 >= 50 and b not in RECURRENTE)) and AC.get((r.dia, b), 0) >= 25)}
        ev.append({"fuente": "satélite", "fecha": d, "lluvia_mm": mm,
                   "rio_m": h, "anegados": an, "observa": "agua visible en la foto"})
else:
    N = pd.read_csv(f"{S}/capital_noticias_eventos_cotejo.csv")
    N = N[N.lluvia_municipio_mm.notna() | N.barrios.notna()]
    for r in N.itertuples():
        d0 = pd.Timestamp(r.desde)
        mm = r.lluvia_municipio_mm if pd.notna(r.lluvia_municipio_mm) and r.lluvia_municipio_mm <= 400 else l3[d0 - pd.Timedelta(days=2): pd.Timestamp(r.hasta)].max()
        bs = {b for b in str(r.barrios).split(";") if b in nombres}
        if mm < 30 and not bs: continue
        ev.append({"fuente": "noticias", "fecha": d0, "lluvia_mm": mm, "rio_m": rio_en(d0), "anegados": bs, "observa": "barrios nombrados"})
EV = pd.DataFrame(ev).sort_values("fecha").reset_index(drop=True)
EV.assign(anegados=EV.anegados.map(lambda s: ";".join(sorted(s)))).to_csv(f"{S}/{CIUDAD}_eventos_escenarios.csv", index=False)
print(f"eventos: {len(EV)} ({EV.fuente.value_counts().to_dict()})")

# ---------- 3. escenarios ----------
# El satélite casi no ve el agua en calles: un día de lluvia sin agua visible no prueba que el barrio no se anegó.
# Por eso los escenarios de lluvia usan solo los eventos de los boletines; el de creciente usa las fotos (agua abierta).
BOL = EV.fuente != "satélite"; SAT = EV.fuente == "satélite"
ESC = {
    "Lluvia 80+ mm, río bajo (<4,5 m)": BOL & (EV.lluvia_mm >= 80) & (EV.rio_m < 4.5),
    "Lluvia 80+ mm, río alto (4,5+ m)": BOL & (EV.lluvia_mm >= 80) & (EV.rio_m >= 4.5),
    "Temporal (150+ mm), cualquier río": BOL & (EV.lluvia_mm >= 150),
    "Creciente (5,5+ m) sin lluvia fuerte": SAT & (EV.lluvia_mm < 40) & (EV.rio_m >= 5.5),
}
if CIUDAD == "corrientes":
    ESC = {"Lluvia 60-120 mm": (EV.lluvia_mm >= 60) & (EV.lluvia_mm < 120), "Lluvia 120+ mm": EV.lluvia_mm >= 120}
filas = []
for b, pd_ in zip(Z.barrio, Z.poblado_desde):
    f = {"barrio": b, "poblado_desde": pd_}
    for k, m in ESC.items():
        e = EV[m & (EV.fecha.dt.year >= pd_)]
        f[f"{k} | eventos"] = len(e); f[f"{k} | anegado"] = int(e.anegados.map(lambda s: b in s).sum())
        f[f"{k} | %"] = round(100 * f[f"{k} | anegado"] / len(e)) if len(e) else np.nan
    filas.append(f)
T = pd.DataFrame(filas)

# ---------- 4. contexto: altura y RN12 ----------
with rasterio.open(f"data/provincias/18/satelite/dem/dem_{CODLOC}.tif") as s:
    zz = Z.to_crs(s.crs)
    med = []
    for g in zz.geometry:
        try:
            a, _ = rasterio.mask.mask(s, [g], crop=True, nodata=-9999, filled=True); a = a[a > -1000]
            med.append(float(np.median(a)) if a.size else np.nan)
        except ValueError:
            med.append(np.nan)
T["altura_rel_m"] = np.round(np.array(med) - np.nanmedian(med), 1)
T.to_csv(f"{S}/{CIUDAD}_escenarios_por_barrio.csv", index=False)

# ---------- planos ----------
G = Z.merge(T, on="barrio")
ks = list(ESC)
nc = 2 if len(ks) > 2 else len(ks); nr = int(np.ceil(len(ks) / nc))
fig, axs = plt.subplots(nr, nc, figsize=(6.2 * nc, 6.2 * nr + 0.6))
axs = np.atleast_1d(axs).ravel()
cmap = matplotlib.colors.ListedColormap(["#f2efe6", "#fde0a6", "#f4a259", "#d9502f", "#8c1d18"])
for ax, k in zip(axs, ks):
    n = int(EV[ESC[k]].shape[0])
    G.plot(ax=ax, color="#dddddd", edgecolor="white", lw=0.3)
    g = G[G[f"{k} | eventos"] >= 1].copy()
    if n >= 10:      # con muchos eventos (creciente) se muestra el porcentaje
        norm = matplotlib.colors.BoundaryNorm([0, 1, 25, 50, 75, 101], cmap.N); col = f"{k} | %"
    else:            # con pocos eventos, en cuántos se anegó (no un porcentaje)
        norm = matplotlib.colors.BoundaryNorm([0, 1, 2, 3, 4, 99], cmap.N); col = f"{k} | anegado"
    g.plot(ax=ax, column=col, cmap=cmap, norm=norm, edgecolor="white", lw=0.3)
    ax.set_title(f"{k}\n({n} eventos {'en fotos' if n >= 10 else 'en boletines'}; "
                 f"{'% de las veces' if n >= 10 else 'en cuántos se anegó'})", fontsize=9); ax.set_axis_off()
    for _, r in g[g[col] >= (50 if n >= 10 else 1)].iterrows():
        c = r.geometry.representative_point(); ax.annotate(r.barrio, (c.x, c.y), fontsize=5.5, ha="center")
h = [matplotlib.patches.Patch(color=cmap(i), label=l) for i, l in enumerate(["no se anegó", "1 evento / 1-24%", "2 eventos / 25-49%", "3 eventos / 50-74%", "4+ eventos / 75%+"])]
h.append(matplotlib.patches.Patch(color="#dddddd", label="sin eventos con gente"))
fig.legend(handles=h, loc="lower center", ncol=3, fontsize=9, frameon=False)
fig.suptitle(f"{CIUDAD.capitalize()}: barrios que se anegaron en eventos observados de cada escenario "
             f"\n(lluvia: boletines/noticias municipales revisados; creciente: fotos satelitales)", fontsize=11)
plt.tight_layout(rect=[0, 0.06, 1, 0.94])
plt.savefig(f"{S}/{CIUDAD}_planos_escenarios.png", dpi=150)
pd.set_option("display.width", 250)
cols = ["barrio", "poblado_desde", "altura_rel_m"] + [c for c in T.columns if c.endswith("| %")]
print(T[cols].sort_values(cols[3], ascending=False).head(30).to_string(index=False))
for k, m in ESC.items(): print(k, int(m.sum()), "eventos")
