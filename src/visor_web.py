# -*- coding: utf-8 -*-
"""Visor web de los radios censales 2022 de Corrientes: una pagina HTML con mapa interactivo (Leaflet), selector de
indicador, filtro por departamento y ciudad, y ficha del radio al tocarlo.

Uso: python src/visor_web.py
Salida: docs/visor/index.html y radios.json ( se puede publicar con GitHub Pages desde /docs)
"""
import json, os
import numpy as np
import pandas as pd
import geopandas as gpd

S = "salidas/provincias/18"
R = pd.read_csv("salidas/goya/radios2022.csv")
R = R[R.prov == 18].merge(pd.read_csv(f"{S}/social_radios2022.csv").drop(columns=["pob", "hogares", "p65m", "h_nbi"]),
                          on="radio", how="left").copy()
V = pd.read_parquet(f"{S}/viviendas_municipio_2022.parquet")
may = lambda c: (V.groupby(["redcoden", c]).totpobv.sum().reset_index().sort_values("totpobv")
                 .groupby("redcoden").tail(1).set_index("redcoden")[c])
AU = pd.read_csv("data/provincias/18/areas_urbanas.csv")
DEP = pd.read_csv("data/provincias/18/departamentos.csv").set_index("dpto").departamento
pc = lambda a, b: (100 * R[a] / R[b].replace(0, np.nan)).round(1)
I = pd.DataFrame({
    "radio": R.radio, "dep": R.dpto.map(DEP),
    "mun": R.radio.map(may("codgl")).map(AU.drop_duplicates("codgl").set_index("codgl").municipio),
    "loc": R.radio.map(may("codloc")).map(AU.set_index("codloc").localidad).fillna("rural u otra localidad"),
    "pob": R.pob, "hog": R.hogares,
    "nbi": pc("h_nbi", "hogares"), "hac": pc("h_hac", "hogares"), "cloaca": pc("h_des_cloaca", "hogares"),
    "agua": pc("h_proc_red", "hogares"), "compu": pc("h_compu", "hogares"), "internet": pc("h_sin_internet", "hogares"),
    "sec": pc("sec20_29", "p20_29"),
    "desoc": (100 * R.desoc14m / (R.ocup14m + R.desoc14m).replace(0, np.nan)).round(1),
    "inac": pc("inac18_64", "p18_64"), "sinos": pc("sin_cobertura", "pob"), "informal": pc("asal_informal", "asalariados"),
    "jub": pc("p65m_jub", "p65m"), "madres": pc("m15_19_madre", "m15_19"),
    "men14": pc("p0_14", "pob"), "may65": pc("p65m", "pob"),
})
car = pd.read_csv(f"{S}/Carencias_y_oferta_radios_2022.csv")[["radio", "categoria", "km_sec"]]
I = I.merge(car, on="radio", how="left")
I["km_sec"] = I.km_sec.round(2)
G = gpd.read_file("data/provincias/18/cartografia/radios2022_ctes.shp").to_crs(22185)
G["radio"] = pd.to_numeric(G.LINK, errors="coerce")
G = G[["radio", "geometry"]].merge(I, on="radio")
G["geometry"] = G.geometry.simplify(12)
G = G.to_crs(4326)
gj = json.loads(G.to_json(drop_id=True))


def red(c):
    return [red(x) for x in c] if isinstance(c[0], list) else [round(c[0], 5), round(c[1], 5)]


for f in gj["features"]:
    f["geometry"]["coordinates"] = red(f["geometry"]["coordinates"])
    f["properties"] = {k: (None if isinstance(v, float) and np.isnan(v) else v) for k, v in f["properties"].items()}


# ---------------------------------------------------------------- capas de contexto (para que se vea sin mapa base)
import glob
from shapely.geometry import LineString, Polygon, mapping
from shapely.ops import unary_union


def _lin(el):
    g = el.get("geometry")
    return LineString([(c["lon"], c["lat"]) for c in g]) if g and len(g) >= 2 else None


def _carga(f):
    return json.load(open(f))["elements"] if os.path.exists(f) else []


def _gj(geoms, props, tol, dec=4):
    feats = []
    for g, p in zip(geoms, props):
        g = g.simplify(tol, preserve_topology=False)
        if g.is_empty:
            continue
        m = mapping(g)
        def red2(c):
            return [red2(x) for x in c] if isinstance(c[0], (list, tuple)) else [round(c[0], dec), round(c[1], dec)]
        m = {"type": m["type"], "coordinates": red2(m["coordinates"])}
        feats.append({"type": "Feature", "geometry": m, "properties": p})
    return feats


CTX = {}
rios, lagos = [], []
for e in _carga("data/provincia_corrientes/osm/osm_agua_dpto.json"):
    t = e.get("tags", {}); ln = _lin(e)
    if ln is None:
        continue
    if t.get("waterway") in ("river",) :
        rios.append((ln, {"n": t.get("name", "")}))
    elif ln.is_closed and len(ln.coords) >= 4 and Polygon(ln.coords).area > 2e-4:
        lagos.append((Polygon(ln.coords), {"n": t.get("name", "")}))
CTX["rios"] = _gj([g for g, _ in rios], [p for _, p in rios], 0.0008)
CTX["lagos"] = _gj([g for g, _ in lagos], [p for _, p in lagos], 0.0008)
rut = [(_lin(e), e.get("tags", {})) for e in _carga("data/provincia_corrientes/osm/osm_rutas_dpto.json")]
rut = [(g, {"r": t.get("ref", "").split(";")[0], "t": 1 if t.get("highway") in ("trunk", "primary") else 2})
       for g, t in rut if g is not None and t.get("highway") in ("trunk", "primary", "secondary")]
CTX["rutas"] = _gj([g for g, _ in rut], [p for _, p in rut], 0.0005)
cal = []
for f in glob.glob("data/*/osm/osm_calles_ciudad.json"):
    for e in _carga(f):
        t = e.get("tags", {}); g = _lin(e)
        if g is None:
            continue
        pr = t.get("highway") in ("primary", "secondary", "tertiary", "trunk")
        cal.append((g, {"p": 1 if pr else 0, "n": t.get("name", "") if pr else ""}))
CTX["calles"] = _gj([g for g, _ in cal], [p for _, p in cal], 0.00004, 5)
# localidades: centro de los radios de cada area urbana del censo 2022
lug = []
Gl = gpd.read_file("data/provincias/18/cartografia/radios2022_ctes.shp")
Gl["radio"] = pd.to_numeric(Gl.LINK, errors="coerce")
loc_r = may("codloc")
for _, a in AU[AU.pob >= 1000].iterrows():
    g = Gl[Gl.radio.isin(loc_r[loc_r == a.codloc].index)]
    if g.empty:
        continue
    g = g.to_crs(22185); g = g[g.area < 3e6] if (g.area < 3e6).any() else g
    c = gpd.GeoSeries([g.union_all().centroid], crs=22185).to_crs(4326).iloc[0]
    lug.append({"n": a.localidad, "p": int(a.pob), "x": round(c.x, 4), "y": round(c.y, 4)})
CTX["lugares"] = lug
open("docs/visor/contexto.json", "w", encoding="utf-8").write(json.dumps(CTX, separators=(",", ":"), ensure_ascii=False))
print("contexto:", {k: len(v) for k, v in CTX.items()}, round(os.path.getsize("docs/visor/contexto.json") / 1e6, 1), "MB")

IND = [  # clave, nombre, mayor es peor
    ("nbi", "Hogares con NBI (%)", True), ("hac", "Hogares con hacinamiento critico (%)", True),
    ("cloaca", "Hogares con desague a cloaca (%)", False), ("agua", "Hogares con agua de red (%)", False),
    ("compu", "Hogares con computadora (%)", False), ("internet", "Hogares sin internet (%)", True),
    ("sec", "20 a 29 anos con secundario completo (%)", False), ("desoc", "Desocupacion (%)", True),
    ("inac", "Inactividad 18 a 64 (%)", True), ("sinos", "Sin obra social, prepaga ni plan estatal (%)", True),
    ("informal", "Asalariados sin descuento jubilatorio (%)", True), ("jub", "65+ que cobra jubilacion o pension (%)", False),
    ("madres", "Madres de 15 a 19 anos (% de las mujeres)", True), ("men14", "Poblacion de 0 a 14 (%)", None),
    ("may65", "Poblacion de 65 y mas (%)", None), ("km_sec", "Km por calles a la secundaria mas cercana", True),
]
html = """<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Corrientes: radios censales 2022</title>
<meta name="claude:search" content="Mapa interactivo de los radios censales 2022 de la provincia de Corrientes. Se elige un indicador social, un departamento y una localidad, y al tocar un radio se ve su ficha con todos los valores. Es un visor tipo atlas o tablero geografico.">
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css">
<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>
<style>
html,body{margin:0;height:100%;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:#1b1b1b}
#app{display:flex;flex-direction:column;height:100%}
header{padding:10px 14px;border-bottom:1px solid #ddd;display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center}
header h1{font-size:16px;margin:0 8px 0 0}
select{font:inherit;font-size:13px;padding:4px 6px;border:1px solid #bbb;border-radius:6px;max-width:100%}
#map{flex:1;background:#f4f4f2}
.leyenda{background:#fff;padding:8px 10px;border-radius:8px;box-shadow:0 1px 4px rgba(0,0,0,.25);font-size:12px;line-height:1.5}
.leyenda i{display:inline-block;width:14px;height:10px;margin-right:6px;vertical-align:middle}
.ficha{font-size:12.5px;line-height:1.45;min-width:220px}.ficha b{font-size:13.5px}.ficha td{padding:1px 6px 1px 0}
.ficha td:last-child{text-align:right;font-variant-numeric:tabular-nums}
.nota{font-size:11px;color:#666}
.lug{background:none;border:0;box-shadow:none;font-weight:600;color:#222;text-shadow:0 0 3px #fff,0 0 3px #fff,0 0 2px #fff}.lug::before{display:none}
.leaflet-control-layers-toggle{background-image:none!important;width:auto!important;height:auto!important;padding:7px 11px;font-size:13px;color:#222;text-decoration:none}.leaflet-control-layers-toggle::after{content:"Capas y mapa base"}
</style></head><body><div id="app">
<header><h1>Corrientes - radios censales 2022</h1>
<select id="ind"></select><select id="dep"><option value="">Toda la provincia</option></select>
<select id="loc"><option value="">Todas las localidades</option></select>
<span class="nota">Toca un radio para ver todos sus valores. Colores por quintiles de la provincia.</span></header>
<div id="map"></div></div>
<script>
const IND = __IND__;
let D = null;
const PAL_MALO = ["#fff5eb","#fdd0a2","#fd8d3c","#d94801","#7f2704"], PAL_BUENO = ["#7f2704","#d94801","#fd8d3c","#fdd0a2","#fff5eb"],
      PAL_NEUTRO = ["#f2f0f7","#cbc9e2","#9e9ac8","#756bb1","#54278f"];
const map = L.map("map", {preferCanvas: true}).setView([-28.8, -58.0], 7);
map.createPane("ctx"); map.getPane("ctx").style.zIndex = 450; map.getPane("ctx").style.pointerEvents = "none";
map.createPane("nom"); map.getPane("nom").style.zIndex = 460; map.getPane("nom").style.pointerEvents = "none";
const base = {
  "Calles (OpenStreetMap)": L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {attribution: "&copy; OpenStreetMap", maxZoom: 19}),
  "Claro (CARTO)": L.tileLayer("https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png", {attribution: "&copy; OpenStreetMap, &copy; CARTO", maxZoom: 19}),
  "Satelite (Esri)": L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", {attribution: "Esri, Maxar", maxZoom: 19})};
base["Claro (CARTO)"].addTo(map);
const capasCtx = {};
fetch("contexto.json").then(r => r.json()).then(C => {
  const r = L.canvas({pane: "ctx"});
  capasCtx["Rios y lagunas"] = L.layerGroup([
    L.geoJSON(C.lagos, {pane: "ctx", renderer: r, style: {color: "#3f7fb5", weight: .6, fillColor: "#8fc1e3", fillOpacity: .9}}),
    L.geoJSON(C.rios, {pane: "ctx", renderer: r, style: {color: "#2f6fa8", weight: 1.6}})]).addTo(map);
  capasCtx["Rutas"] = L.geoJSON(C.rutas, {pane: "ctx", renderer: r, style: f => ({color: "#333", weight: f.properties.t === 1 ? 1.8 : .9})}).addTo(map);
  const calles = L.geoJSON(C.calles, {pane: "ctx", renderer: r, style: f => ({color: "#222", weight: f.properties.p ? 1.1 : .35, opacity: .8})});
  capasCtx["Calles (desde zoom 12)"] = calles;
  const nombres = L.layerGroup(C.lugares.map(l => L.marker([l.y, l.x], {pane: "nom", interactive: false,
    icon: L.divIcon({className: "", html: "", iconSize: [0, 0]})}).bindTooltip(l.n, {permanent: true, direction: "center", className: "lug", pane: "nom"})));
  capasCtx["Nombres de localidades"] = nombres;
  const zoomCtx = () => { const z = map.getZoom();
    if (z >= 12) calles.addTo(map); else map.removeLayer(calles);
    nombres.eachLayer(m => { const ok = z >= 10 || (z >= 8 && C.lugares.find(l => l.n === m.getTooltip().getContent()).p >= 5000) || C.lugares.find(l => l.n === m.getTooltip().getContent()).p >= 20000;
      if (ok) m.openTooltip(); else m.closeTooltip(); }); };
  nombres.addTo(map); map.on("zoomend", zoomCtx); zoomCtx();
  L.control.layers(base, capasCtx, {collapsed: true}).addTo(map);
});
const selI = document.getElementById("ind"), selD = document.getElementById("dep"), selL = document.getElementById("loc");
IND.forEach(([k, n]) => selI.add(new Option(n, k)));
let cortes = [], capa = null, ley = null;
const fmt = v => v == null ? "-" : (Math.round(v * 10) / 10).toLocaleString("es-AR");
function quintiles(k) {
  const v = D.features.map(f => f.properties[k]).filter(x => x != null).sort((a, b) => a - b);
  return [0.2, 0.4, 0.6, 0.8].map(q => v[Math.floor(q * (v.length - 1))]);
}
function pal() { const m = IND.find(x => x[0] === selI.value)[2]; return m === true ? PAL_MALO : m === false ? PAL_BUENO : PAL_NEUTRO; }
function color(v) { if (v == null) return "#ffffff"; let i = 0; while (i < 4 && v > cortes[i]) i++; return pal()[i]; }
function ficha(p) {
  let h = `<div class="ficha"><b>Radio ${p.radio}</b><br>${p.loc} - Municipio ${p.mun || "-"} - Dpto. ${p.dep}<table>`;
  h += `<tr><td>Poblacion</td><td>${fmt(p.pob)}</td></tr><tr><td>Hogares</td><td>${fmt(p.hog)}</td></tr>`;
  IND.forEach(([k, n]) => h += `<tr><td>${n}</td><td>${fmt(p[k])}</td></tr>`);
  if (p.categoria && p.categoria !== "resto") h += `<tr><td colspan=2><i>${p.categoria}</i></td></tr>`;
  return h + "</table></div>";
}
function dibujar() {
  const k = selI.value; cortes = quintiles(k);
  if (capa) map.removeLayer(capa);
  const filtro = f => (!selD.value || f.properties.dep === selD.value) && (!selL.value || f.properties.loc === selL.value);
  capa = L.geoJSON(D, {filter: filtro, style: f => ({fillColor: color(f.properties[k]), fillOpacity: .62, color: "#555", weight: .35}),
    onEachFeature: (f, l) => l.bindPopup(ficha(f.properties), {maxWidth: 320, maxHeight: 320})}).addTo(map);
  if (ley) map.removeControl(ley);
  ley = L.control({position: "bottomright"});
  ley.onAdd = () => { const d = L.DomUtil.create("div", "leyenda"); const p = pal(), c = cortes;
    const r = ["hasta " + fmt(c[0]), fmt(c[0]) + " a " + fmt(c[1]), fmt(c[1]) + " a " + fmt(c[2]), fmt(c[2]) + " a " + fmt(c[3]), "mas de " + fmt(c[3])];
    d.innerHTML = "<b>" + IND.find(x => x[0] === k)[1] + "</b><br>" + r.map((t, i) => `<i style="background:${p[i]}"></i>${t}`).join("<br>"); return d; };
  ley.addTo(map);
}
function encuadrar() { if (capa && capa.getLayers().length) map.fitBounds(capa.getBounds(), {padding: [10, 10]}); }
selI.onchange = dibujar;
selD.onchange = () => { selL.length = 1;
  [...new Set(D.features.filter(f => f.properties.dep === selD.value).map(f => f.properties.loc))].sort()
    .forEach(l => selL.add(new Option(l, l)));
  dibujar(); encuadrar(); };
selL.onchange = () => { dibujar(); encuadrar(); };
fetch("radios.json").then(r => r.json()).then(j => { D = j;
  [...new Set(D.features.map(f => f.properties.dep))].sort().forEach(d => selD.add(new Option(d, d)));
  dibujar(); });
</script></body></html>"""
html = html.replace("__IND__", json.dumps([[k, n, m] for k, n, m in IND], ensure_ascii=False))
os.makedirs("docs/visor", exist_ok=True)
open("docs/visor/radios.json", "w", encoding="utf-8").write(json.dumps(gj, separators=(",", ":"), ensure_ascii=False))
open("docs/visor/index.html", "w", encoding="utf-8").write(html)
print("radios:", len(G), "| docs/visor/index.html:", round(os.path.getsize("docs/visor/index.html") / 1e6, 1), "MB")
