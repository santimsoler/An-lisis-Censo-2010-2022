"""Boletines de prensa de la Municipalidad de Goya (celda 15): eventos de lluvia con anegamientos/evacuados en la ciudad,
milímetros informados, barrios nombrados, y cotejo con lo que muestran las fotos ópticas y el radar en esos días."""
import re, numpy as np, pandas as pd
S = "salidas/provincias/18/inundaciones"
B = pd.read_csv("data/provincias/18/boletines_goya/boletines_goya/boletines.csv")
B["texto_relevante"] = B.texto_relevante.fillna("")
LL = re.compile(r"lluvi|precipitac|mil[ií]metros|temporal|tormenta", re.I)
AG = re.compile(r"anegad|anegamiento|inundad|evacuad|agua en (las )?vivienda|ingres[óo] agua", re.I)
COVID = re.compile(r"covid|coronavirus|pandemia", re.I)
# frases con lluvia caída: "cayeron 155 milímetros", "registró 80 mm", "acumulado de 370 milímetros"
CAIDA = re.compile(r"(cay[eé]ron|ca[ií]dos?|registr\w+|acumul\w+|precipitaci\w+ de|pluvi[oó]metro\w*|totaliz\w+|llovieron|llovi[oó])[^.|]{0,60}?(\d{1,3}(?:[.,]\d)?)\s*(?:mil[ií]metros|mm\b)", re.I)
filas = []
for r in B.itertuples():
    t = r.texto_relevante
    parr = [p for p in t.split(" || ") if LL.search(p)]
    ag = [p for p in parr if AG.search(p) and not COVID.search(p)]
    caida = [float(m.group(2).replace(",", ".")) for p in parr for m in CAIDA.finditer(p)]
    filas.append({"fecha": r.fecha, "lluvia_informada_mm": max(caida) if caida else np.nan, "anegamiento_por_lluvia": bool(ag),
                  "barrios": r.barrios_en_parrafos_agua if bool(ag) and isinstance(r.barrios_en_parrafos_agua, str) else "",
                  "extracto": (ag[0] if ag else (parr[0] if parr else ""))[:400], "url": r.url})
E = pd.DataFrame(filas)
E.to_csv(f"{S}/goya_boletines_lluvia.csv", index=False)
A = E[E.anegamiento_por_lluvia].copy()
A["f"] = pd.to_datetime(A.fecha)
A["evento"] = (A.f.diff().dt.days.fillna(99) > 7).cumsum()          # boletines a menos de una semana: mismo evento
EV = A.groupby("evento").agg(desde=("fecha", "min"), hasta=("fecha", "max"), boletines=("fecha", "size"),
                             lluvia_max_mm=("lluvia_informada_mm", "max"),
                             barrios=("barrios", lambda s: ";".join(sorted({b for x in s for b in x.split(";") if b}))))
# cotejo con fotos ópticas (± días) y radar
X = pd.read_csv(f"{S}/goya_barrios_vecinos_todos_optico.csv"); X1 = pd.read_csv(f"{S}/goya_barrios_vecinos_optico.csv")
X["Los Chacales_exceso"] = X.dia.map(X1.set_index("dia")["Los Chacales_exceso"])
X["f"] = pd.to_datetime(X.dia)
RA = pd.read_csv(f"{S}/goya_pasadas.csv"); RA["f"] = pd.to_datetime(RA.dia)
alias = {"Francisco 1": "Francisco I", "Francisco Primero": "Francisco I", "Itatí": "Virgen de Itatí", "Leandro Alem": "Leandro N. Alem",
         "Santa Lucía": "Santa Lucia", "San Martín": "Gral. San Martín", "Scofano": "Villa Scofano", "Eucaliptus": "Los Eucaliptus",
         "Alberdi": "Juan B. Alberdi", "Aeroclub": "Aeroclub (100 Viv:)", "Santa Rosa de Lima": "Sta. Rosa de Lima"}
out = []
for e in EV.itertuples():
    d0, d1 = pd.Timestamp(e.desde) - pd.Timedelta(days=4), pd.Timestamp(e.hasta) + pd.Timedelta(days=4)
    fo = X[(X.f >= d0) & (X.f <= d1)]
    ra = RA[(RA.f >= d0) & (RA.f <= d1)]
    nb = [alias.get(b, b) for b in e.barrios.split(";") if b]
    nb = [b for b in nb if f"{b}_exceso" in X.columns]
    vistos = []
    if len(fo):
        mx = fo[[f"{b}_exceso" for b in nb]].max() if nb else pd.Series(dtype=float)
        vistos = [b for b in nb if mx.get(f"{b}_exceso", np.nan) >= 1]
        top = fo.filter(like="_exceso").max().sort_values(ascending=False)
        top = [f"{k[:-7]} {v:.0f}" for k, v in top.items() if v >= 3][:5]
    out.append({"desde": e.desde, "hasta": e.hasta, "boletines": e.boletines, "lluvia_max_mm": e.lluvia_max_mm,
                "barrios_boletin": ";".join(nb), "fotos": ";".join(fo.dia), "radar": ";".join(ra.dia.astype(str)),
                "barrios_boletin_con_agua_en_foto": ";".join(vistos),
                "barrios_con_mas_agua_en_foto": ";".join(top) if len(fo) else ""})
O = pd.DataFrame(out); O.to_csv(f"{S}/goya_boletines_eventos_cotejo.csv", index=False)
pd.set_option("display.width", 260); pd.set_option("display.max_colwidth", 70)
print(len(E), "boletines;", E.anegamiento_por_lluvia.sum(), "con anegamientos por lluvia;", len(O), "eventos")
print(O.to_string(index=False))
c = O[O.fotos != ""]
n_b = sum(len([b for b in x.split(";") if b]) for x in c.barrios_boletin)
n_v = sum(len([b for b in x.split(";") if b]) for x in c.barrios_boletin_con_agua_en_foto)
print(f"\neventos con foto a ±4 días: {len(c)}; barrios nombrados {n_b}; con agua en la foto {n_v}")
