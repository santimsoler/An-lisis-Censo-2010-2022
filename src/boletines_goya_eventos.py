"""Boletines de prensa de la Municipalidad de Goya (celda 15): eventos de lluvia con anegamientos/evacuados en la ciudad,
milímetros informados, barrios nombrados, y cotejo con lo que muestran las fotos ópticas y el radar en esos días."""
import re, os, numpy as np, pandas as pd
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
# barrios: solo si la misma oración habla de anegamiento/agua en el barrio. Se descartan oraciones sobre obras,
# estaciones de bombeo, reservorios, saneamiento o cronogramas, y "laguna X"/"estación X" (la laguna, no el barrio).
import glob, unicodedata
def sn(x): return unicodedata.normalize("NFKD", x).encode("ascii", "ignore").decode().lower()
BARR = [b for b in pd.read_csv(f"{S}/goya_barrios_poblado_desde.csv").barrio] + ["Francisco 1", "Francisco Primero", "Santa Lucía", "Scófano", "Itatí", "Leandro Alem", "Alberdi", "Chacal", "El Chacal", "Ñapindá", "Ñande Roga", "Ñánde Róga"]
ALIAS = {"Francisco 1": "Francisco I", "Francisco Primero": "Francisco I", "Santa Lucía": "Santa Lucia", "Scófano": "Villa Scofano",
         "Itatí": "Virgen de Itatí", "Leandro Alem": "Leandro N. Alem", "Alberdi": "Juan B. Alberdi", "Chacal": "Los Chacales",
         "El Chacal": "Los Chacales", "Ñapindá": "Ñapinda", "Ñande Roga": "Ñanderoga", "Ñánde Róga": "Ñanderoga"}
OK = re.compile(r"aneg|inund|evacu|desbord|agua (en|dentro de) (las|sus) (casas|viviendas)|ingres\w* (el )?agua|afectad|asistid|anegad|bajo (el )?agua|zona baja|achique|desagot", re.I)
NO = re.compile(r"estaci[oó]n(es)? de bombeo|reservorio|saneamiento|desmaleza|cronograma|m[oó]dulos? alimentari|descacharr|vacunaci|licitaci|obra de|pavimento|cord[oó]n cuneta|cloaca", re.I)
por_fecha = {}
for f in glob.glob("data/provincias/18/boletines_goya/boletines_goya/textos/*.txt"):
    t = re.sub(r"\s+", " ", open(f).read())
    bs = set()
    ors = re.split(r"(?<=[.;:!?])\s+", t)
    for i, o in enumerate(ors):
        ctx = (ors[i - 1] if i else "") + " " + o            # la oración anterior puede decir "anegados" y esta listar barrios
        if not OK.search(ctx) or NO.search(o) or COVID.search(ctx): continue
        on = sn(o)
        for b in BARR:
            bn = sn(b)
            for m in re.finditer(r"\b" + re.escape(bn) + r"\b", on):
                antes = on[max(0, m.start() - 12):m.start()]
                if re.search(r"(laguna|estacion|reservorio|canal|avenida|av\.|calle|ruta)\s*$", antes) and not re.search(r"barrio\s*$", antes): continue
                bs.add(ALIAS.get(b, b))
    por_fecha[os.path.basename(f)[:10]] = ";".join(sorted(bs))
llueve = dict(zip(B.fecha, B.texto_relevante.map(lambda t: bool(LL.search(t)))))
E["anegamiento_por_lluvia"] = E.anegamiento_por_lluvia | ((E.fecha.map(por_fecha).fillna("") != "") & E.fecha.map(llueve).fillna(False))
E["barrios"] = [por_fecha.get(d, "") if a else "" for d, a in zip(E.fecha, E.anegamiento_por_lluvia)]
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
