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
MUNICIPIO = os.environ.get("MUNICIPIO", "goya")
M = MUNICIPIOS[MUNICIPIO]
DATA = os.path.join("data", MUNICIPIO)      # insumos propios del municipio
SAL = os.path.join("salidas", MUNICIPIO)    # resultados del municipio
os.makedirs(SAL, exist_ok=True)
