"""Goya: separa el agua que aparece tras lluvias fuertes en la laguna (agua intermitente que ve el radar)
de la que aparece a más de 100 m de ella (calles y lotes). Cuenta solo fotos desde que el barrio tiene gente."""
import zipfile,io,json,numpy as np,pandas as pd,geopandas as gpd,rasterio.features
from rasterio.transform import Affine,rowcol
from pyproj import Transformer
from scipy.ndimage import distance_transform_edt
S="salidas/provincias/18/inundaciones"
zr=zipfile.ZipFile("data/provincias/18/inundaciones/inundaciones_goya.zip"); R="inundaciones_goya/"
gr=json.loads(zr.read(R+"grilla.json")); Tr=Affine(*gr["transform"])
acc=cnt=None
for f in [x for x in zr.namelist() if x.endswith(".npz")][::2]:
    m=np.load(io.BytesIO(zr.read(f)))["m"]
    if acc is None: acc=np.zeros(m.shape,"uint16"); cnt=np.zeros(m.shape,"uint16")
    if m.shape!=acc.shape: continue
    v=m!=128; acc+=((m&1)>0)&v; cnt+=v
frR=acc/np.maximum(cnt,1)
zo=zipfile.ZipFile("data/provincias/18/inundaciones/optico_goya.zip"); O="optico_goya/"
go=json.loads(zo.read(O+"grilla.json")); To=Affine(*go["transform"]); H,W=go["alto"],go["ancho"]
# radar -> grilla óptica (vecino más cercano)
cc,rr=np.meshgrid(np.arange(W),np.arange(H)); xs,ys=To*(cc+0.5,rr+0.5)
if gr["epsg"]!=go["epsg"]: xs,ys=Transformer.from_crs(go["epsg"],gr["epsg"],always_xy=True).transform(xs,ys)
r2,c2=rowcol(Tr,xs.ravel(),ys.ravel()); r2=np.clip(np.array(r2),0,frR.shape[0]-1); c2=np.clip(np.array(c2),0,frR.shape[1]-1)
lagR=(frR[r2,c2]>=0.2).reshape(H,W)
dist=distance_transform_edt(~lagR)*10
F=pd.read_csv(f"{S}/goya_optico_fotos.csv").set_index("dia")
X=pd.read_csv(f"{S}/goya_barrios_vecinos_todos_optico.csv")
X1=pd.read_csv(f"{S}/goya_barrios_vecinos_optico.csv")
X["Los Chacales_exceso"]=X.dia.map(X1.set_index("dia")["Los Chacales_exceso"])
Z=gpd.read_file(f"{S}/goya_barrios_vecinos_todos.gpkg").to_crs(go["epsg"])
Z=pd.concat([Z,gpd.read_file(f"{S}/goya_barrios_vecinos.gpkg").to_crs(go["epsg"]).query("barrio=='Los Chacales'")])
out=[]
for b in Z.barrio:
    g=Z[Z.barrio==b].geometry.iloc[0]
    msk=rasterio.features.rasterize([(g,1)],out_shape=(H,W),transform=To,fill=0,dtype="uint8")>0
    lag_ha=(lagR&msk).sum()*100/1e4
    col=f"{b}_exceso"
    if col not in X: continue
    for d in X[(X.lluvia_3d>=40)&(X[col]>=1)].dia:
        r=F.loc[d]; r=r.iloc[0] if isinstance(r,pd.DataFrame) else r
        m=np.load(io.BytesIO(zo.read(O+"img/"+r.archivo)))["m"]
        w=((m&2)>0)&msk&(m!=128)
        if w.sum()==0: continue
        dd=dist[w]
        out.append(dict(barrio=b,dia=d,laguna_radar_ha=round(lag_ha,1),agua_ha=round(w.sum()*100/1e4,2),
            pct_en_laguna=round(100*(dd==0).mean()),pct_hasta_100m=round(100*(dd<=100).mean()),pct_lejos_300m=round(100*(dd>300).mean()), agua_fuera_laguna_ha=round((dd>0).sum()*100/1e4,2), agua_a_mas_100m_ha=round((dd>100).sum()*100/1e4,2)))
D=pd.DataFrame(out); D.to_csv(f"{S}/goya_barrios_agua_vs_laguna.csv",index=False)

DESDE={"Los Chacales":2005}   # dato del usuario: en 2010 ya vivía gente, empezó a poblarse unos años antes
P=pd.read_csv(f"{S}/goya_barrios_poblacion_todos.csv").set_index("barrio")
LS = pd.read_csv(f"{S}/goya_barrios_poblado_desde.csv").set_index("barrio")   # Landsat año por año (src/urbanizacion_landsat.py)
def desde(b):
    # con gente: dato del usuario; si no, 2010 si el censo 2010 ya da 100+ habitantes, 2022 si recién en 2022
    # (antes de 2010 no hay dato todavía: falta la celda 11)
    if b in DESDE: return DESDE[b]
    if b in LS.index and LS.loc[b, "nota"] == "creció desde campo": return LS.loc[b, "poblado_desde"]
    if b in LS.index and LS.loc[b, "nota"] == "ya urbanizado antes de 1990": return 1985
    if b not in P.index: return np.nan
    if P.loc[b,"pob_2010"]>=100: return 2010
    if P.loc[b,"pob_2022"]>=100: return 2022
    return np.nan
D["poblado_desde"]=D.barrio.map(desde)
D["con_gente"]=D.dia.str[:4].astype(int)>=D.poblado_desde.fillna(9999)
D.to_csv(f"{S}/goya_barrios_agua_vs_laguna.csv",index=False)
pd.set_option("display.width",220)
print(D[D.barrio=="Los Chacales"].to_string(index=False))
R=D.groupby("barrio").agg(laguna_radar_ha=("laguna_radar_ha","first"),fotos_con_agua=("dia","size"),
   fotos_con_gente=("con_gente","sum"),
   fotos_agua_lejos_de_laguna_con_gente=("agua_a_mas_100m_ha",lambda v:int(((v>=0.5)&D.loc[v.index,"con_gente"]).sum())),
   ha_mediana_lejos=("agua_a_mas_100m_ha","median"),ha_mediana_en_laguna=("agua_ha","median"))
R=R.sort_values(["fotos_agua_lejos_de_laguna_con_gente","fotos_con_gente"],ascending=False)
R.to_csv(f"{S}/goya_barrios_resumen_laguna_vs_calle.csv")
print(R.head(25).to_string())
