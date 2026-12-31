"""Corrientes capital: noticias oficiales (Municipio/Provincia) sobre lluvias y anegamientos (celda 17).
Milímetros informados por el Municipio, barrios nombrados, y cotejo con la lluvia de la estación Corrientes Aero (SMN, vía
GHCN), con ERA5 y con las fotos/radar."""
import re, json, io, zipfile, numpy as np, pandas as pd
S = "salidas/provincias/18/inundaciones"
N = pd.read_csv("data/provincias/18/noticias_capital/noticias_capital/noticias.csv")
N = N[N.fecha.notna()].copy(); N["texto_relevante"] = N.texto_relevante.fillna("")
j = json.load(open("data/provincias/18/barrios/osm_barrios_18021.json")); els = j.get("elements", j) if isinstance(j, dict) else j
nombres = sorted({re.sub(r"(?i)^barrio\s+", "", e.get("tags", {}).get("name", "")).strip() for e in els if len(e.get("tags", {}).get("name", "")) > 3}, key=len, reverse=True)
nombres = [n for n in nombres if len(n) > 3]
nombres += ["La Olla", "Costa Esperanza", "Pirayuí", "Molina Punta", "San Gerónimo", "Popular", "Ponce", "Santa Rita", "Ciudades Correntinas",
            "San Ignacio", "Bañado Norte", "Camba Cuá", "17 de Agosto", "Laguna Seca", "Doctor Montaña", "Arazaty", "Microcentro", "centro"]
CAIDA = re.compile(r"(?:cay[eé]ron|ca[ií]d[ao]s?|registr\w+|acumul\w+|precipit\w+|llovieron|llovi[oó]|totaliz\w+)[^.|]{0,50}?(\d{1,3}(?:[.,]\d)?)\s*(?:mil[ií]metros|mm\b)", re.I)
AG = re.compile(r"anegad|anegamiento|inundad|evacuad|autoevacuad|agua en (las )?vivienda|colaps", re.I)
filas = []
for r in N.itertuples():
    t = r.texto_relevante
    mm = [float(m.group(1).replace(",", ".")) for m in CAIDA.finditer(t)]
    mm = [x for x in mm if x != 45]
    bar = sorted({n for n in set(nombres) if re.search(r"\b" + re.escape(n) + r"\b", t)})
    filas.append({"fecha": str(r.fecha)[:10], "titulo": r.titulo, "lluvia_informada_mm": max(mm) if mm else np.nan,
                  "anegamiento": bool(AG.search(t)), "barrios": ";".join(bar[:25]), "url": r.url})
E = pd.DataFrame(filas).sort_values("fecha")
frec = pd.Series([b for x in E.barrios for b in x.split(";") if b]).value_counts() / len(E)
fijos = set(frec[frec > 0.4].index)          # nombres que aparecen en casi todas las noticias (pie de página, direcciones)
print("nombres descartados por aparecer en casi todas las noticias:", fijos)
E["barrios"] = E.barrios.map(lambda x: ";".join(b for b in x.split(";") if b and b not in fijos))
E.to_csv(f"{S}/capital_noticias_lluvia.csv", index=False)
est = pd.read_csv("data/provincias/18/lluvia_estaciones/lluvia_estaciones/ARM00087166.csv", parse_dates=["fecha"]).set_index("fecha").mm
z = zipfile.ZipFile("data/provincias/18/inundaciones/optico_corrientes.zip")
era = pd.read_csv(io.BytesIO(z.read("optico_corrientes/lluvia_diaria_1980.csv"))); era.index = pd.to_datetime(era.time); era = era.precipitation_sum
FO = pd.read_csv(f"{S}/corrientes_optico_fotos.csv"); FO["f"] = pd.to_datetime(FO.dia)
RA = pd.read_csv(f"{S}/corrientes_pasadas.csv"); RA["f"] = pd.to_datetime(RA.dia)
L = E[E.lluvia_informada_mm.notna() | E.anegamiento].copy(); L["f"] = pd.to_datetime(L.fecha)
L["ev"] = (L.f.diff().dt.days.fillna(99) > 3).cumsum()
out = []
for _, g in L.groupby("ev"):
    d0, d1 = g.f.min(), g.f.max(); v = (d0 - pd.Timedelta(days=2), d1)
    o = FO[(FO.f >= d0 - pd.Timedelta(days=1)) & (FO.f <= d1 + pd.Timedelta(days=5))]
    ra = RA[(RA.f >= d0 - pd.Timedelta(days=1)) & (RA.f <= d1 + pd.Timedelta(days=3))]
    out.append({"desde": d0.date(), "hasta": d1.date(), "noticias": len(g), "anegamiento": g.anegamiento.any(),
                "lluvia_municipio_mm": g.lluvia_informada_mm.max(),
                "estacion_SMN_mm": est[v[0]:v[1]].sum() if len(est[v[0]:v[1]]) else np.nan,
                "estacion_SMN_dias_con_dato": len(est[v[0]:v[1]]), "ERA5_mm": round(era[v[0]:v[1]].sum()),
                "barrios": ";".join(sorted({b for x in g.barrios for b in x.split(";") if b}))[:300],
                "fotos": ";".join(f"{x.dia} {x.pct_anegado:.1f}%" for x in o.itertuples()),
                "radar": ";".join(f"{x.dia} {x.pct_urbano_sensible:.2f}%" for x in ra.itertuples())})
O = pd.DataFrame(out); O.to_csv(f"{S}/capital_noticias_eventos_cotejo.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 60)
print(O[O.anegamiento | (O.lluvia_municipio_mm >= 60)].drop(columns=["barrios"]).to_string(index=False))
q = O.dropna(subset=["lluvia_municipio_mm"]); q = q[q.estacion_SMN_dias_con_dato > 0]
print("\nmunicipio vs SMN vs ERA5 (eventos con ambos):", len(q)); print(q[["lluvia_municipio_mm", "estacion_SMN_mm", "ERA5_mm"]].describe().round(0))
