"""Cotejo de eventos de lluvia/inundación reportados por la prensa y el municipio con lo que tenemos:
lluvia ERA5 de esos días, y fotos ópticas o pasadas de radar a pocos días del evento y qué agua mostraron."""
import io, zipfile, pandas as pd, numpy as np
S = "salidas/provincias/18/inundaciones"
EV = [  # ciudad, inicio, fin, lluvia reportada, qué se reportó, fuente
 ("goya", "1998-04-11", "1998-04-15", "330 a 600 mm en horas", "gran inundación de Semana Santa, 40.000 evacuados", "Nortecorrientes / TN Goya"),
 ("goya", "2018-05-07", "2018-05-10", "hasta 300 mm en el sur provincial", "barrios anegados, autoevacuados, derrumbe de barranca", "Diario de Cuyo"),
 ("goya", "2019-01-05", "2019-01-14", "155 mm el 10/1; 370 mm en la serie; 800 mm en 50 días", "Los Chacales con evacuados, Francisco I asistido", "Boletín municipal"),
 ("goya", "2024-01-08", "2024-01-11", "420 mm", "Santa Clara y Los Chacales los más afectados; canales en Santa Clara", "Ámbito / Cadena 3 / boletín municipal"),
 ("goya", "2026-01-16", "2026-01-16", "80 mm", "calles anegadas", "Ground News"),
 ("goya", "2026-09-24", "2026-10-14", "más de 700 mm en 20 días (provincia)", "Goya entre las más complicadas, evacuados", "Perfil"),
 ("corrientes", "2024-03-03", "2024-03-03", "200 a 300 mm en unas 5 horas", "peor temporal de su historia; anegado incluso el microcentro; La Olla", "Ámbito / Conclusión"),
 ("corrientes", "2025-12-21", "2025-12-21", "210 mm (INTA El Sombrero); 300 mm en 35 h", "anegamientos en barrios", "Elonce / Misiones Online"),
 ("corrientes", "2025-12-25", "2025-12-25", "142 mm (SMN, récord diario); 528 mm en el mes", "colapso de desagües, zonas aisladas", "Perfil / Canal 12"),
]
def lluvia(c):
    z = zipfile.ZipFile(f"data/provincias/18/inundaciones/optico_{c}.zip")
    return pd.read_csv(io.BytesIO(z.read(f"optico_{c}/lluvia_diaria_1980.csv"))).set_index("time").precipitation_sum
filas = []
for c, d0, d1, mm, que, fte in EV:
    L = lluvia(c); FO = pd.read_csv(f"{S}/{c}_optico_fotos.csv"); RA = pd.read_csv(f"{S}/{c}_pasadas.csv")
    era = L[d0:d1].sum(); era30 = L[(pd.Timestamp(d1) - pd.Timedelta(days=30)).strftime("%Y-%m-%d"):d1].sum()
    t0, t1 = pd.Timestamp(d0) - pd.Timedelta(days=3), pd.Timestamp(d1) + pd.Timedelta(days=10)
    fo = FO[(pd.to_datetime(FO.dia) >= t0) & (pd.to_datetime(FO.dia) <= t1)]
    dcol = "dia" if "dia" in RA else RA.columns[0]
    ra = RA[(pd.to_datetime(RA[dcol].astype(str).str[:10]) >= t0) & (pd.to_datetime(RA[dcol].astype(str).str[:10]) <= t1)]
    pcol = [k for k in RA.columns if "anegad" in k or "pct" in k][:1]
    filas.append({"ciudad": c, "evento": f"{d0}" + ("" if d0 == d1 else f" a {d1[5:]}"), "lluvia_reportada": mm, "lluvia_ERA5_mm": round(era),
                  "ERA5_30d": round(era30), "reportado": que, "fuente": fte,
                  "fotos_opticas": "; ".join(f"{r.dia} {'(bruma)' if r.descartada else ''}{r.pct_anegado:.1f}% ciudad" for r in fo.itertuples()) or "ninguna",
                  "radar": "; ".join(f"{str(getattr(r, dcol))[:10]} {getattr(r, pcol[0]):.2f}%" for r in ra.itertuples()) if pcol else f"{len(ra)} pasadas"})
T = pd.DataFrame(filas); T.to_csv(f"{S}/cotejo_noticias.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 90)
print(T.drop(columns=["fuente", "reportado"]).to_string(index=False))
print(RA.columns.tolist())
