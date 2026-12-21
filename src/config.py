# -*- coding: utf-8 -*-
"""Municipio a procesar. Se elige con la variable de entorno MUNICIPIO (por defecto, goya).

Para sumar otro municipio: agregar su entrada en MUNICIPIOS, poner sus insumos en data/<municipio>/
(cartografia, OSM, escuelas, salud, construcciones) y correr los scripts con MUNICIPIO=<municipio>.
Los microdatos de los censos (data/censo_raw/) son nacionales y sirven para todos.
"""
import os

MUNICIPIOS = {
    "goya": {
        "nombre": "Goya", "provincia": "Corrientes", "prov": 18,
        "dpto": 18070,                      # codigo INDEC del departamento
        "localidad": 18070020,              # codigo INDEC de la localidad cabecera (censos 2010 y 2022)
        "municipios_2010": [180140, 180137],  # codigos de municipio del censo 2010 (Goya y Carolina), para migracion
        "centro": (-59.265, -29.143),       # lon, lat del centro de la ciudad
        "fracciones_ciudad_2010": [1807001, 1807020, 1807021, 1807022],  # fracciones que encuadran la ciudad (2010)
    },
}
# resto de los departamentos de cada provincia: se cargan solos de data/provincias/<prov>/departamentos.csv
# (departamentos_provincia.py). La clave es el nombre del departamento sin tildes ni espacios (ej.: "pasodeloslibres").
import csv, unicodedata
_slug = lambda s: unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower().replace(" ", "")
_raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _f in sorted(__import__("glob").glob(os.path.join(_raiz, "data", "provincias", "*", "departamentos.csv"))):
    for _r in csv.DictReader(open(_f, encoding="utf-8")):
        _k = _slug(_r["departamento"])
        if _k in MUNICIPIOS:
            continue
        MUNICIPIOS[_k] = {"nombre": _r["departamento"], "cabecera": _r["cabecera"], "provincia": "Corrientes",
                          "prov": int(float(_r["dpto"])) // 1000, "dpto": int(float(_r["dpto"])),
                          "localidad": int(float(_r["codloc_cabecera"])),
                          "centro": (float(_r["lon_centro"]), float(_r["lat_centro"])),
                          "municipios_2010": [int(x) for x in _r.get("municipios", "").split(";") if x]}
MUNICIPIOS["goya"].setdefault("cabecera", "Goya")
# toda la provincia como un "departamento" (solo paginas de escala departamento): atlas provincial por radio
MUNICIPIOS["provincia_corrientes"] = {"nombre": "Provincia de Corrientes", "provincia": "Corrientes", "prov": 18, "dpto": 18,
                                      "centro": (-58.0, -28.7), "provincia_entera": True}
MUNICIPIO = os.environ.get("MUNICIPIO", "goya")
M = MUNICIPIOS[MUNICIPIO]
DATA = os.path.join("data", MUNICIPIO)      # insumos propios del municipio
SAL = os.path.join("salidas", MUNICIPIO)    # resultados del municipio
os.makedirs(SAL, exist_ok=True)
# bases nacionales del censo (replica_wisconsin.py: radios{anio}.csv y nbi_hogar{anio}.parquet de todo el pais)
NAC = os.environ.get("NAC", os.path.join("salidas", "goya"))
