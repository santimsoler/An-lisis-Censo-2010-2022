"""Goya: qué parte del agua que marca cada foto en cada barrio cae sobre zona construida (GHSL 2020, 10%+ construido),
fuera del agua frecuente en fotos secas. Sirve para separar casas anegadas de agua en baldíos, canales o el riacho."""
import io,json,zipfile,numpy as np,pandas as pd,geopandas as gpd,rasterio,rasterio.features
from rasterio.warp import reproject,Resampling
from rasterio.transform import Affine
S="salidas/provincias/18/inundaciones"
zo=zipfile.ZipFile("data/provincias/18/inundaciones/optico_goya.zip");O="optico_goya/"
g=json.loads(zo.read(O+"grilla.json"));T=Affine(*g["transform"]);W,H=g["ancho"],g["alto"]
F=pd.read_csv(f"{S}/goya_optico_fotos.csv").set_index("dia")
ld=lambda d: np.load(io.BytesIO(zo.read(O+"img/"+F.loc[d,"archivo"])))["m"]
# construido 2020 (GHSL) en la grilla
b=np.zeros((H,W),"float32")
with rasterio.open("data/provincias/18/satelite/construido/construido2020_18070020.tif") as s:
    a=s.read(1).astype("float32"); a[a>10000]=np.nan
    reproject(a,b,src_transform=s.transform,src_crs=s.crs,dst_transform=T,dst_crs=f"EPSG:{g['epsg']}",resampling=Resampling.nearest,src_nodata=np.nan,dst_nodata=0)
cons=(b/10000)>=0.10
# agua frecuente en fotos secas
sec=[d for d in F.index if F.loc[d,"seco_base"] and not F.loc[d,"descartada"]]
acc=np.zeros((H,W));n=np.zeros((H,W))
for d in sec:
    m=ld(d); v=m!=128; acc+=((m&2)>0)&v; n+=v
perm=(acc/np.maximum(n,1))>0.15
Z=gpd.read_file(f"{S}/goya_barrios_vecinos_todos.gpkg").to_crs(g["epsg"])
E=pd.read_csv(f"{S}/goya_eventos_escenarios.csv")
s=E[(E.fuente=="satélite")&E.anegados.notna()]
rows=[]
for r in s.itertuples():
    d=r.fecha[:10]; m=ld(d); w=((m&2)>0)&(m!=128)&~perm
    for bb in r.anegados.split(";"):
        geo=Z[Z.barrio==bb].geometry
        if geo.empty: continue
        mk=rasterio.features.rasterize([(geo.iloc[0],1)],out_shape=(H,W),transform=T,fill=0,dtype="uint8")>0
        ww=w&mk; tot=ww.sum()
        rows.append(dict(dia=d,barrio=bb,ha=round(tot*0.01,2),pct_en_construido=round(100*(ww&cons).sum()/max(tot,1)),pct_barrio_construido=round(100*(mk&cons).mean()/max(mk.mean(),1e-9))))
R=pd.DataFrame(rows); R.to_csv(f"{S}/goya_fotos_agua_en_construido.csv",index=False)
pd.set_option("display.width",200)
print(R.groupby("barrio").agg(fotos=("dia","size"),ha_med=("ha","median"),en_construido_med=("pct_en_construido","median"),barrio_construido=("pct_barrio_construido","first")).sort_values("fotos",ascending=False).to_string())
