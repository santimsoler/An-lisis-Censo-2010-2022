# -*- coding: utf-8 -*-
"""
Comparacion visual con "Mapas y Estadisticas de Goya" (2015): replica 2010 por fraccion censal (la unidad que uso
el estudio), con los mismos cortes de clase y colores de cada mapa. A la izquierda la pagina del PDF original.
"""
import numpy as np, pandas as pd, geopandas as gpd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.backends.backend_pdf import PdfPages

import sys
from config import M, SAL, DATA   # municipio elegido (variable de entorno MUNICIPIO)
ARCH = sys.argv[1] if len(sys.argv) > 1 else f"{SAL}/radios2010_completo.csv"
R = pd.read_csv(ARCH); R = R[R.dpto == M["dpto"]].copy()
R["frac"] = R.radio // 100
F = R.drop(columns=["radio", "dpto", "prov"]).groupby("frac").sum().reset_index()
g = gpd.read_file(f"{DATA}/cartografia/radios2010/radios2010_goya.shp")
g = g[g.COD_2010.str.startswith(str(M["dpto"]))].to_crs(22185)
g["frac"] = pd.to_numeric(g.COD_2010) // 100
G = g.dissolve("frac").reset_index()[["frac", "geometry"]].merge(F, on="frac", how="left")
g["radio"] = pd.to_numeric(g.COD_2010)
GR = g.dissolve("radio").reset_index()[["radio", "geometry"]].merge(R, on="radio", how="left")   # por radio
CIUDAD = M["fracciones_ciudad_2010"]           # fracciones de la ciudad de Goya
x0, y0, x1, y1 = G[G.frac.isin(CIUDAD)].total_bounds
pad = 0.12 * max(x1 - x0, y1 - y0)
CAJA = (x0 - pad, y0 - pad, x1 + pad, y1 + pad)

pnbi = 100 * G.pob_nbi / G.pers_hog if "pob_nbi" in G else None
hnbi = 100 * G.h_nbi / G.hogares
insuf = 100 * G.h_incal_insuf / G.hogares
insuf_r = 100 * GR.h_incal_insuf / GR.hogares
PUR = ["#eef4fb", "#b3cde3", "#8c96c6", "#8856a7", "#810f7c"]
VER = ["#edf8fb", "#b2e2e2", "#66c2a4", "#2ca25f", "#006d2c"]
AZU = ["#ffffcc", "#a1dab4", "#41b6c4", "#2c7fb8", "#253494"]
casos = [  # titulo, valores, cortes, colores, ciudad?, pagina del PDF original (imagen)
    ("Poblacion con NBI - ciudad", pnbi, [12, 20, 30, 40], PUR, True, "w_35-035.jpg", "p. 33"),
    ("Poblacion con NBI - departamento", pnbi, [15, 25, 35, 50], PUR, False, "w_36-036.jpg", "p. 34"),
    ("Hogares con NBI - ciudad", hnbi, [5, 10, 15, 20], VER, True, "w_39-039.jpg", "p. 37"),
    ("Hogares con NBI - departamento", hnbi, [10, 20, 30, 40], VER, False, "w_40-040.jpg", "p. 38"),
    ("Hogares con conexion insuficiente - ciudad", insuf_r, [10, 25, 50, 75], AZU, True, "w_82-082.jpg", "p. 80"),
    ("Hogares con conexion insuficiente - departamento", insuf_r, [25, 70], ["#253494", "#41b6c4", "#ffffcc"], False,
     "w_83-083.jpg", "p. 81"),
]
fmt = lambda x: f"{x:.0f}"
OUT = f"{SAL}/Comparacion_mapas_Wisconsin_vs_replica_2010.pdf"
with PdfPages(OUT) as pdf:
    casos = [c for c in casos if c[1] is not None]
    for tit, v, br, cols, ciudad, wimg, pag in casos:
        por_radio = len(v) == len(GR)
        D = GR if por_radio else G
        k = np.searchsorted(br, np.nan_to_num(v.to_numpy(), nan=-1), side="right")
        fc = [cols[c] if np.isfinite(x) else "#bdbdbd" for c, x in zip(k, v)]
        fig, ax = plt.subplots(1, 2, figsize=(14, 9.5))
        ax[0].imshow(plt.imread(f"src/pdf/{wimg}")); ax[0].set_axis_off()
        ax[0].set_title(f"Wisconsin (2015), {pag}", fontsize=12)
        D.plot(ax=ax[1], color=fc, edgecolor="#333333", linewidth=0.4 if por_radio else 0.6)
        if por_radio and v.isna().any():
            D[v.isna().to_numpy()].plot(ax=ax[1], facecolor="none", edgecolor="#333333", hatch="///", linewidth=0.4)
        if ciudad and not por_radio:
            ax[1].set_xlim(CAJA[0], CAJA[2]); ax[1].set_ylim(CAJA[1], CAJA[3])
            for _, r in G.iterrows():
                if r.frac in CIUDAD:
                    c = r.geometry.representative_point()
                    if True:
                        ax[1].annotate(f"fr. {int(r.frac) % 100}\n{v[_]:.1f}%".replace(".", ","), (c.x, c.y),
                                       fontsize=8, ha="center", va="center",
                                       bbox=dict(boxstyle="round,pad=0.2", fc="white", alpha=0.7, lw=0))
        if ciudad:
            ax[1].set_xlim(CAJA[0], CAJA[2]); ax[1].set_ylim(CAJA[1], CAJA[3])
        ax[1].set_axis_off()
        ax[1].set_title("Replica con microdatos 2010, " + ("por radio" if por_radio else "por fraccion") + ", mismos cortes", fontsize=12)
        lab = [f"Menos de {fmt(br[0])}%"] + [f"{fmt(br[j])} - {fmt(br[j + 1])}%" for j in range(len(br) - 1)] + [f"Mas de {fmt(br[-1])}%"]
        hand = [Patch(facecolor=c, edgecolor="#333333", label=l) for c, l in zip(cols, lab)]
        if por_radio and v.isna().any():
            hand.append(Patch(facecolor="#bdbdbd", edgecolor="#333333", hatch="///", label="Sin datos"))
        ax[1].legend(handles=hand,
                     loc="lower right", fontsize=10, title="Censo 2010, en %", framealpha=0.95)
        fig.suptitle(tit, fontsize=15, fontweight="bold")
        fig.text(0.5, 0.015, "Replica: Censo 2010 completo (cuestionario basico, REDATAM INDEC CPV2010B, consultas por radio); "
                 "cartografia CONICET.", fontsize=8, ha="center", color="#444444")
        fig.tight_layout(rect=(0, 0.03, 1, 0.95))
        pdf.savefig(fig); plt.close(fig)
print(OUT)
print(pd.DataFrame({"frac": G.frac % 100, "hog_nbi": hnbi.round(1), "insuf": insuf.round(1)}).to_string(index=False))
