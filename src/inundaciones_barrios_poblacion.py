"""Goya: desde cuándo está poblado/construido cada barrio, para no contar como "se anegaba" un lugar que era campo.

Por zona de barrio (salidas/.../goya_barrios_vecinos[_todos].gpkg):
  - población 2010 y 2022: radios censales repartidos según la superficie construida (GHSL) de cada parte del radio.
  - superficie construida (GHSL, 100 m) en cada época disponible: 2010 y 2020 de la celda 6, y 1975-2015 de la celda 11
    si está (data/provincias/18/urbanizacion/construido/construido<año>_18070020.tif).
  - año desde el que el barrio está construido: primera época con al menos 5% de su superficie construida.
Después se recalcula el resumen de fotos con agua contando solo las fotos posteriores a ese año.
Uso: python src/inundaciones_barrios_poblacion.py [todos]
"""
import sys as _s, os as _o; _s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__)))
import glob, os, re, sys, warnings
import numpy as np, pandas as pd, geopandas as gpd
import rasterio, rasterio.mask
warnings.filterwarnings("ignore")

SUF = "_todos" if len(sys.argv) > 1 and sys.argv[1] == "todos" else ""
S = "salidas/provincias/18/inundaciones"
Z = gpd.read_file(f"{S}/goya_barrios_vecinos{SUF}.gpkg").to_crs(22185)

rasters = {}
for f in glob.glob("data/provincias/18/satelite/construido/construido*_18070020.tif") + \
         glob.glob("data/provincias/18/urbanizacion/construido/construido*_18070020.tif"):
    rasters[int(re.search(r"construido(\d{4})_", f).group(1))] = f
anios = sorted(rasters)
print("épocas de superficie construida disponibles:", anios)


def construido(geo, f):
    with rasterio.open(f) as src:
        g = gpd.GeoSeries([geo], crs=22185).to_crs(src.crs)
        a, _ = rasterio.mask.mask(src, list(g), crop=True, all_touched=False, nodata=0, filled=True)
        celdas = rasterio.mask.mask(src, list(g), crop=True, all_touched=False, nodata=255, filled=True)[0]
        n = (celdas != 255).sum() if src.dtypes[0] == "uint8" else a.size
        return float(a[a > 0].sum()) / (max(int((a >= 0).sum()), 1) * 10000)      # m2 construidos / m2 de la zona


for an in anios:
    Z[f"pct_construido_{an}"] = [round(100 * construido(g, rasters[an]), 1) for g in Z.geometry]


# población por zona: radio censal repartido según la superficie construida 2010 (o 2020) dentro del radio
def pob_zona(shp, col_link, tabla, anio_ghsl):
    R = gpd.read_file(shp).to_crs(22185)
    R["radio"] = pd.to_numeric(R[col_link], errors="coerce")
    R = R.merge(pd.read_csv(tabla)[["radio", "pob"]], on="radio")
    R = R[R.intersects(Z.union_all().buffer(500))]
    with rasterio.open(rasters[anio_ghsl]) as src:
        def peso(geo):
            g = gpd.GeoSeries([geo], crs=22185).to_crs(src.crs)
            try:
                a, _ = rasterio.mask.mask(src, list(g), crop=True, nodata=0, filled=True)
                return float(a[a > 0].sum())
            except ValueError:
                return 0.0
        R["w"] = [peso(g) for g in R.geometry]
        out = []
        for geo in Z.geometry:
            tot = 0.0
            for _, r in R[R.intersects(geo)].iterrows():
                parte = r.geometry.intersection(geo)
                w = peso(parte)
                tot += r.pob * (w / r.w if r.w > 0 else parte.area / r.geometry.area)
            out.append(round(tot))
    return out


Z["pob_2010"] = pob_zona("data/provincias/18/cartografia/radios2010_ctes.shp", "COD_2010",
                         "salidas/provincias/18/radios2010_completo.csv", 2010)
Z["pob_2022"] = pob_zona("data/provincias/18/cartografia/radios2022_ctes.shp", "LINK",
                         "salidas/provincias/18/social_radios2022.csv", 2020)
Z["densidad_2022_hab_ha"] = (Z.pob_2022 / (Z.area / 1e4)).round(1)


def desde(r):
    for an in anios:
        if r[f"pct_construido_{an}"] >= 5:
            return an
    return np.nan
Z["construido_desde"] = Z.apply(desde, axis=1)
# si recién aparece en la primera época disponible, puede ser más viejo: se marca
Z["nota"] = np.where(Z.construido_desde == anios[0], f"ya construido en {anios[0]} (puede ser anterior)",
                     np.where(Z.construido_desde.isna(), "menos de 5% construido en todas las épocas", ""))

# resumen de fotos con agua contando solo las posteriores a la urbanización
X = pd.read_csv(f"{S}/goya_barrios_vecinos{SUF}_optico.csv")
L = X[X.lluvia_3d >= 40]
filas = []
for _, z in Z.iterrows():
    b = z.barrio; e = L[f"{b}_exceso"]; an = z.construido_desde
    post = L.dia.str[:4].astype(int) >= (an if pd.notna(an) else 9999)
    filas.append({"barrio": b, "pob_2010": z.pob_2010, "pob_2022": z.pob_2022, "construido_desde": an, "nota": z.nota,
                  **{f"pct_construido_{a}": z[f"pct_construido_{a}"] for a in anios},
                  "fotos_lluvia_40mm": int(e.notna().sum()), "con_agua_todas": int((e >= 1).sum()),
                  "fotos_desde_urbanizado": int((e.notna() & post).sum()), "con_agua_desde_urbanizado": int(((e >= 1) & post).sum()),
                  "fechas_con_agua_desde_urbanizado": ", ".join(L.loc[(e >= 1) & post, "dia"]),
                  "fechas_con_agua_antes": ", ".join(L.loc[(e >= 1) & ~post, "dia"])})
RES = pd.DataFrame(filas).sort_values(["con_agua_desde_urbanizado", "pob_2022"], ascending=False)
RES.to_csv(f"{S}/goya_barrios_poblacion{SUF}.csv", index=False)
pd.set_option("display.width", 250)
print(RES.drop(columns=[c for c in RES if c.startswith("fechas")]).head(45).to_string(index=False))
print()
for _, r in RES.head(15).iterrows():
    print(f"{r.barrio}: con agua desde que está construido -> {r.fechas_con_agua_desde_urbanizado or '-'} | antes -> {r.fechas_con_agua_antes or '-'}")
