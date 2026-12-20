# -*- coding: utf-8 -*-
"""Mapas de acceso a la salud publica (lee salida/accesibilidad_salud.gpkg)."""
import os
import sys
import numpy as np, pandas as pd, geopandas as gpd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
from shapely.geometry import Point
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from capas_osm import fondo
from config import M, SAL, DATA   # municipio elegido (variable de entorno MUNICIPIO)

OUT = SAL
R = gpd.read_file(f"{OUT}/accesibilidad_salud.gpkg", layer="radios")
E = gpd.read_file(f"{OUT}/accesibilidad_salud.gpkg", layer="efectores")
C = gpd.read_file(f"{OUT}/accesibilidad_salud.gpkg", layer="casas")
LIM = R.union_all().buffer(500)
b = R.total_bounds; p = 0.03 * (b[2] - b[0]); CAJA_D = (b[0] - p, b[1] - p, b[2] + p, b[3] + p)
c = gpd.GeoSeries([Point(*M["centro"])], crs=4326).to_crs(R.crs).iloc[0]
u = R[(R.TIPO == "U") & (R.centroid.distance(c) < 5000)].total_bounds; pu = 0.06 * max(u[2] - u[0], u[3] - u[1])
CAJA_C = (u[0] - pu, u[1] - pu, u[2] + pu, u[3] + pu)
FUENTE = "Fuente: REFES 2024 (solo efectores publicos provinciales y municipales); INDEC Censo 2022; construcciones Overture Maps; red vial OpenStreetMap."
EST = [(1, "*", "#67000d", 260, "Hospital Regional"), (2, "s", "#08519c", 60, "Atencion diaria con especialidades"),
       (3, "o", "#41ab5d", 40, "Sala (atencion 3 o mas dias)")]
fmt = lambda x: f"{x:g}".replace(".", ",")


def pagina(pdf, tit, sub, escala, col=None, cortes=None, cmap="OrRd", unidad="", casas=None):
    caja = CAJA_C if escala == "ciudad" else CAJA_D
    fig = plt.figure(figsize=(8.3, 11.7)); ax = fig.add_axes([0.04, 0.10, 0.92, 0.76])
    n = len(cortes) + 1; cm = plt.get_cmap(cmap); cols = [cm(0.15 + 0.8 * i / (n - 1)) for i in range(n)]
    et = [f"menos de {fmt(cortes[0])}"] + [f"{fmt(a)} a {fmt(b)}" for a, b in zip(cortes[:-1], cortes[1:])] + [f"{fmt(cortes[-1])} o mas"]
    if casas is None:
        v = R[col]; k = np.searchsorted(cortes, v.fillna(-1e9).to_numpy(), side="right")
        R.plot(ax=ax, color=[cols[i] if np.isfinite(x) else (.85, .85, .85, 1) for i, x in zip(k, v)],
               edgecolor="white" if escala == "ciudad" else "#888", linewidth=0.4, zorder=1)
    else:
        R.boundary.plot(ax=ax, color="#bbb", linewidth=0.3, zorder=1)
        v = C[casas]; k = np.searchsorted(cortes, v.fillna(1e9).to_numpy(), side="right")
        ax.scatter(C.geometry.x, C.geometry.y, s=1.2 if escala != "ciudad" else 1.6, c=[cols[i] for i in k], linewidths=0, zorder=9)
    ax.set_xlim(caja[0], caja[2]); ax.set_ylim(caja[1], caja[3]); ax.set_aspect("equal"); ax.axis("off")
    fondo(ax, escala, caja, limite=LIM)
    hand = [Patch(facecolor=c_, edgecolor="#555", label=e) for c_, e in zip(cols, et)]
    for niv, mk, color, s, etq in EST:
        q = E[E.nivel == niv]
        ax.scatter(q.geometry.x, q.geometry.y, marker=mk, s=s, c=color, edgecolors="white", linewidths=0.8, zorder=15)
        hand.append(Line2D([], [], marker=mk, ls="", markerfacecolor=color, markeredgecolor="white", markersize=9, label=etq))
    fig.text(0.5, 0.955, tit, ha="center", fontsize=14, fontweight="bold"); fig.text(0.5, 0.925, sub, ha="center", fontsize=10, color="#444")
    fig.legend(handles=hand, loc="lower center", ncol=3, fontsize=8, frameon=False, bbox_to_anchor=(0.5, 0.035), title=unidad, title_fontsize=9)
    fig.text(0.5, 0.012, FUENTE, ha="center", fontsize=6.3, color="#555")
    pdf.savefig(fig, dpi=200); plt.close(fig)


with PdfPages(f"{OUT}/Atlas_salud_publica_Goya.pdf") as pdf:
    for esc in ["departamento", "ciudad"]:
        lugar = "Departamento Goya" if esc == "departamento" else "Ciudad de Goya"
        pagina(pdf, "Poblacion sin obra social, prepaga ni plan estatal", f"{lugar} - censo 2022, por radio", esc, "% sin cobertura", [35, 45, 55, 65], "Purples", "% de la poblacion")
        pagina(pdf, "Distancia a un centro publico con atencion diaria", f"{lugar} - desde cada vivienda, por calles y caminos", esc,
               cortes=[1, 2, 5, 10, 20] if esc == "departamento" else [0.5, 1, 1.5, 2, 3], cmap="OrRd", unidad="km", casas="d2")
        pagina(pdf, "Distancia a cualquier efector publico de salud", f"{lugar} - desde cada vivienda, por calles y caminos", esc,
               cortes=[1, 2, 5, 10, 20] if esc == "departamento" else [0.5, 1, 1.5, 2, 3], cmap="YlOrRd", unidad="km", casas="d3")
    pagina(pdf, "Distancia al Hospital Regional", "Departamento Goya - desde cada vivienda, por calles y caminos", "departamento",
           cortes=[2, 5, 10, 20, 40], cmap="RdPu", unidad="km", casas="d1")
print("ok")
