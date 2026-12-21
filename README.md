# Análisis de los censos 2010 y 2022 por municipio

Lic. Santiago Martínez Soler

Atlas y estadísticas de los censos 2010 y 2022 para municipios argentinos, con el detalle de cada radio censal. Empieza por **Goya (Corrientes)**: réplica del estudio "Mapas y Estadísticas de Goya" (Municipalidad de Goya y Universidad de Wisconsin-Madison, 2015, sobre el censo 2010), su actualización con el censo 2022 y ampliaciones sobre migración, acceso a la escuela y a la salud pública, trabajo, jubilaciones, hábitat y una tipología de barrios. Después se sigue con el resto de Corrientes y, más adelante, con las demás ciudades del país.

## Corrientes: los 25 departamentos y el total provincial

En Corrientes cada municipio es independiente: no hay una ciudad cabecera del departamento. Cada atlas de departamento tiene primero las páginas del departamento entero y después las de cada **área urbana de sus municipios que vale la pena mapear**: localidades del censo 2022 con 2.000 habitantes o más (criterio urbano del INDEC) y al menos 3 radios. Son 44 en la provincia; por ejemplo, en Concepción, Santa Rosa y Concepción del Yaguareté Corá (Tabay y Tatacuá no llegan), y en San Miguel, San Miguel y Loreto. La lista está en `data/provincias/18/areas_urbanas.csv` (columna `mapa`) y la arma `src/areas.py`; `src/atlas_departamento.py` genera los atlas. El municipio de cada vivienda sale del censo 2022 (75 municipios; casi todos los radios caen enteros en uno). La tabla `data/provincias/18/departamentos.csv` (`src/departamentos_provincia.py`) trae, para cada departamento, la cabecera, su población, los municipios que lo forman y los recuadros para bajar OpenStreetMap. `src/config.py` la lee y deja disponibles todos los departamentos con `MUNICIPIO=<nombre sin tildes ni espacios>` (por ejemplo `pasodeloslibres`, `curuzucuatia`, `capital`).

| Resultado | Script | Archivo |
|---|---|---|
| Indicadores de Wisconsin 2010 y 2022 por departamento y provincia | `resumen_provincia.py` | `salidas/provincias/18/Wisconsin_departamentos_{2010,2022}.csv` |
| Indicadores sociales 2022 por departamento (y localidad más poblada contra resto) | `social_provincia.py` | `salidas/provincias/18/Social_departamentos_2022.csv`, `social_radios2022.csv` |
| Migración 2010 y 2022 de cada departamento | `migracion.py` (con `MUNICIPIO`) y `migracion_provincia.py` | `salidas/<departamento>/Migracion_*.xlsx`, `salidas/provincias/18/Migracion_departamentos_2010_2022.csv` |
| Emigración de cada municipio: quiénes vivían en él en 2005 y en 2010 vivían en otro municipio u otra provincia (destinos, edad, educación) y estimación 2022 | `migracion_localidades.py` | `salidas/provincias/18/Migracion_municipios_2010_2022.xlsx` |
| Atlas provincial por departamento (2010, 2022 y cambio) | `atlas_provincial.py` | `atlas/provincias/18/Atlas_Corrientes_por_departamento.pdf` y `Indicadores_Corrientes_por_departamento.xlsx` |
| Mapas por radio 2010 y 2022 lado a lado, cada departamento | `mapas_comparados.py` | `atlas/<departamento>/Mapas_<departamento>_comparados_2010_2022.pdf` |
| 2010 mejorado, 2022 comparable y 2022 nuevo, cada departamento con sus áreas urbanas (la réplica exacta de Wisconsin 2010 queda solo para Goya) | `atlas_departamento.py` | `atlas/<departamento>/Atlas_<departamento>_2010_metodo_mejorado.pdf`, `_2022_comparable_2010.pdf`, `_2022_metodo_nuevo.pdf` |
| Las 4 versiones para toda la provincia por radio (Wisconsin por fracción, como el estudio) | `mapas_wisconsin.py` y `mapas_goya.py` con `MUNICIPIO=provincia_corrientes` | `atlas/provincias/18/Atlas_Corrientes_*.pdf` |
| Atlas social (informalidad, ramas, jubilaciones, privación, zonas, crecimiento, tipología), cada departamento | `analisis_social.py` y `mapas_social.py` | `atlas/<departamento>/Atlas_social_<departamento>.pdf`, `salidas/<departamento>/Analisis_social_*.xlsx` |
| Atlas escolar, cada departamento | `mapas_escolares.py` | `atlas/<departamento>/Atlas_escolar_<departamento>_2022.pdf` |
| Acceso a la salud pública por departamento | `salud_provincia.py` | `salidas/provincias/18/Salud_acceso_departamentos.csv` |
| Distancia a la escuela primaria y secundaria, cada departamento | `accesibilidad_escolar.py` (con `MUNICIPIO`) y `escuelas_provincia.py` | `salidas/<departamento>/accesibilidad_escolar_*.csv`, `salidas/provincias/18/Escuelas_*.csv` |
| Ficha de cada municipio (74): indicadores 2010 y 2022, variación, su área urbana, el departamento y la provincia | `fichas_municipales.py` | `atlas/<departamento>/Fichas_municipales_<departamento>.pdf`, `atlas/provincias/18/Fichas_municipales_Corrientes.pdf`, `salidas/provincias/18/Fichas_municipales_2010_2022.xlsx` |
| Plano de radios 2022 de cada área urbana (número fracción-radio sobre las calles; en las ciudades con muchos radios, cuadrantes ampliados) y tabla con los valores de cada radio | `planos_localidad.py` (con `MUNICIPIO`) | `atlas/<departamento>/Planos_radios_<departamento>_2022.pdf`, `salidas/<departamento>/Planos_radios_2022.csv` |
| Segregación de la pobreza estructural en cada área urbana, 2010 y 2022: índice de disimilitud de hogares con y sin NBI, I de Moran y bolsones (LISA) | `segregacion.py` | `atlas/<departamento>/Segregacion_<departamento>.pdf`, `atlas/provincias/18/Segregacion_areas_urbanas_Corrientes.pdf`, `salidas/provincias/18/Segregacion_areas_urbanas_2010_2022.csv` |
| Carencias y oferta pública cercana: radios con NBI alto lejos de un centro de salud público o de una secundaria, por área urbana | `carencia_oferta.py` | `atlas/<departamento>/Carencias_y_oferta_<departamento>.pdf`, `salidas/provincias/18/Carencias_y_oferta_*.csv` |
| Visor web de todos los radios 2022 de la provincia (indicador, departamento, localidad y ficha de cada radio) | `visor_web.py` | `docs/visor/index.html` y `radios.json` (se publica con GitHub Pages desde la carpeta `docs`) |
| Altura de cada radio sobre el nivel del agua, construcciones que estuvieron bajo agua (1984-2021) y crecimiento de la mancha urbana 2010-2020, por área urbana | `riesgo_expansion.py` | `atlas/<departamento>/Riesgo_hidrico_y_expansion_<departamento>.pdf`, `salidas/provincias/18/Riesgo_*.csv` |
| Centros de salud públicos con coordenadas: REFES ubicado por dirección y validado, más OpenStreetMap | `salud_ubicada.py` | `data/provincias/18/salud/refes_publicos_ubicados.csv` |

El microdato 2010 es completo en las localidades de menos de 50.000 habitantes. En Corrientes solo Capital y Goya son muestra, y para esas dos el censo completo por radio sale del REDATAM (`colab/corrientes_1_redatam2010_colab.py`).

**Mapas del departamento (zona rural).** En las páginas del departamento entero no van los servicios de red (agua de red, cloaca, conexión a agua y desagüe, pavimento, alumbrado, recolección, bocas de tormenta, transporte), que solo existen en los ejidos urbanos y están en las páginas de cada ciudad. Las densidades usan cortes fijos en escala logarítmica (1, 5, 25, 100, 500 y 2.000 hab/km², proporcionales al grupo: 0,25 para menores de 15, por ejemplo), porque con quintiles todo el campo caía en la primera clase; los porcentajes usan quintiles de todos los radios del departamento. Las reglas están en `src/escala_rural.py`; Goya conserva los cortes del estudio de Wisconsin en sus versiones de réplica. `src/rehacer_paginas_departamento.py` rehace solo las páginas del departamento de los atlas ya armados.

**Nitidez y tamaño.** En los departamentos, las páginas de la ciudad van en vectores (nítidas al hacer zoom) y las del departamento entero, que son sobre todo zona rural, como imagen comprimida (`RASTER_DPTO=1` y `src/comprimir_pdf.py`), para que el repositorio no pase de 2 GB. Los atlas de Goya quedan como estaban. La tipología de radios es relativa a cada departamento: "consolidado" en Berón de Astrada no es lo mismo que en Capital. Las zonas de evolución de cada área urbana se van a armar con los barrios por ordenanza (y RENABAP) cuando estén descargados (`colab/corrientes_5_barrios_colab.py`); mientras tanto los atlas sociales de los departamentos no traen las páginas de zonas.

**Salud pública.** Los establecimientos públicos del REFES se ubican en su localidad, porque el registro no trae coordenadas: la distancia mide bien el acceso desde el campo y los pueblos, pero no distingue barrios dentro de una ciudad (para eso está el análisis exacto de Goya). En la provincia, el 8,2% de la población vive a más de 10 km en línea recta de un hospital público y el 4,3%, a más de 20 km. Los departamentos más alejados son General Paz (23% a más de 20 km), Berón de Astrada (20%) y Esquina (17%).

**Escuelas.** 1.966 escuelas con coordenadas (Georef) y su nivel según el padrón oficial 2026; la distancia se mide por calles y caminos de toda la provincia (la escuela más cercana puede estar en otro departamento) desde cada construcción. Cuando Georef ubica una escuela fuera del área de la localidad que dice el padrón, se la mueve al centro de esa localidad (83 casos; por ejemplo, el colegio de Paso de la Patria figuraba en San Cosme). En la provincia, el 7,2% de los chicos de 13 a 17 vive a más de 5 km de una secundaria; en General Paz, San Miguel y Empedrado, más del 20%. La inasistencia sube con la distancia: 8% de los que viven a menos de 1 km de una secundaria no va a la escuela, contra 19% entre 5 y 10 km y 26% a más de 10 km.

**Carencias y oferta pública.** La distancia a la secundaria es por calles desde cada construcción. La de la salud es en línea recta a los centros públicos con coordenadas: los del REFES ubicados por dirección con Georef u OpenStreetMap (celda `colab/corrientes_6_salud_relieve_agua_construido_colab.py`; 184 de 433 con ubicación válida) más los de OpenStreetMap (`salud_ubicada.py`). Donde se ubica menos del 70% de los que el REFES tiene para la localidad, la salud no se evalúa: quedan evaluadas 17 de las 44 ciudades.

**Riesgo hídrico y expansión.** Con la celda 6: relieve Copernicus DEM 30 m, agua JRC Global Surface Water y superficie construida JRC GHSL 2010 y 2020 (`data/provincias/18/satelite/`). La altura es sobre el nivel del agua permanente más cercana y el DEM es de superficie (incluye techos y árboles, 2 a 4 m de error): sirve para ver qué barrios son más bajos, no para predecir inundaciones. Las inundaciones por lluvia dentro de las ciudades casi no aparecen como agua en las imágenes Landsat. El GHSL subestima el crecimiento de los barrios de casas bajas y dispersas.

**Centro de cada ciudad y zonas.** El centro de referencia es la plaza principal (`data/provincias/18/centros_urbanos.csv`, armada con `centros_urbanos.py`): en Goya la plaza Mitre y en Corrientes la peatonal Junín; en el resto, la plaza de OpenStreetMap junto a la municipalidad, la municipalidad o, si no hay datos, el centro del casco (columna `metodo`; se puede corregir a mano). En el análisis social, la zona Centro son los radios a menos de 400 m a 1,5 km de ese punto, según el tamaño de la ciudad, y las demás zonas se nombran por su rumbo desde la plaza (Norte, Norte lejano...). Cuando estén los barrios por ordenanza, reemplazan estas zonas.

**Emigración por municipio.** Ningún censo pregunta la localidad de nacimiento, solo la provincia. El de 2010 sí registra el municipio donde se vivía en 2005, y con eso se ve quiénes se fueron de cada municipio entre 2005 y 2010 y adónde. El de 2022 solo registra la provincia de residencia en 2017: los que se fueron de cada municipio entre 2017 y 2022 se estiman con la parte de cada municipio en la salida de 2005-2010, y los nacidos en cada municipio que viven en otra provincia, con su parte en la población provincial; son aproximaciones.

**Segregación.** Goya era en 2010 la ciudad más segregada de la provincia: el 41,7% de sus hogares con NBI tendría que haber cambiado de radio para igualar la mezcla; en 2022, 30,3%, y la parte de los hogares con NBI que vive en bolsones bajó de 30,5% a 17,9%. En la ciudad de Corrientes la disimilitud bajó (29,3 a 25,5) pero los bolsones crecieron (12,6% a 17,3% de los hogares con NBI); en Esquina pasaron de 10,6% a 20,7%, y en Virasoro concentran un tercio de los hogares con NBI en los dos censos. Moran y LISA solo se calculan con 8 radios o más, y la disimilitud de los pueblos con pocos radios es poco estable.

**Nivel educativo 2022.** Se usa el máximo nivel de instrucción (MNI) del INDEC, no los años de estudio (AESC), que tienen el problema de códigos que corrigieron De Grande y Salvia en poblaciones.org (marzo de 2026). MNI marca como ignorado (99) a quien llegó al terciario, la universidad o un posgrado sin decir si lo terminó; esas personas tienen el secundario completo y se cuentan así. La corrección mueve 0,1 punto el secundario completo de 20 a 29 años (Corrientes: 59,27% a 59,36%).

**Censo 2010 completo por radio de toda la provincia:** `data/provincias/18/redatam2010/` (52 tablas del REDATAM) y `salidas/provincias/18/radios2010_completo.csv` (1.632 radios, 992.595 habitantes). Los mapas comparados de Capital y Goya usan esta base; en los demás departamentos el microdato 2010 ya era completo.

**Resultados provinciales**

| | 2010 | 2022 |
|---|---|---|
| Hogares con NBI | 15,6% | 11,4% |
| Jóvenes de 20 a 29 con secundario completo o más | 49,9% | 59,3% |
| Inactivos de 18 a 64 | 36,8% | 33,4% |
| Inactivos de 25 a 54 (Wisconsin) | 30,6% | 26,2% |

- **NBI:** bajó en los 25 departamentos. Los más altos en 2022 son Concepción (27,7%), Lavalle (21,4%) y Saladas (20,1%); los más bajos, San Cosme, Itatí y Mercedes (alrededor de 8%).
- **Trabajo (2022):** el 54,7% de los ocupados no aporta a la jubilación; va de 47,6% en Santo Tomé y 48,8% en Capital a 74% en Lavalle. El 43,8% no tiene obra social, prepaga ni plan estatal.
- **Migración 2005-2010:** la mayoría de los departamentos perdió población por migración. Goya perdió 2,7 personas cada 100 habitantes y Sauce, 5. Los que más ganaron fueron San Cosme, San Martín, Monte Caseros e Ituzaingó.

## Estructura

- `src/config.py`: datos de cada municipio (códigos INDEC, centro de la ciudad, municipios del censo 2010). Se elige con la variable de entorno `MUNICIPIO` (por defecto `goya`).
- `data/censo_raw/`: microdatos nacionales de los censos (sirven para todos los municipios; no incluidos por tamaño).
- `data/<municipio>/`: insumos propios de cada municipio (cartografía, OpenStreetMap, escuelas, salud, construcciones, tablas del REDATAM).
- `salidas/<municipio>/`: resultados de cada municipio.
- `colab/`: celdas de Google Colab para bajar lo que no se descarga directamente (REDATAM del INDEC, OpenStreetMap, escuelas, salud, construcciones).

Para sumar un municipio: agregar su entrada en `src/config.py`, correr las celdas de `colab/` con su recuadro y poner los insumos en `data/<municipio>/`. Algunas ubicaciones manuales (salas de salud sin coordenadas, por ejemplo) son propias de cada municipio.

## Cuatro versiones del atlas

| Versión | Script | Qué es |
|---|---|---|
| 2010, método Wisconsin | `mapas_wisconsin.py 2010` | Censo 2010 completo con las mismas unidades, cortes y definiciones del estudio |
| 2010, método mejorado | `mapas_goya.py 2010` | Todo por radio, clases por quintiles, errores del estudio corregidos |
| 2022, comparable con 2010 | `mapas_wisconsin.py 2022` | Censo 2022 llevado a la geografía 2010 y con los cortes de Wisconsin |
| 2022, método nuevo | `mapas_goya.py 2022` | Geografía 2022 propia y NBI oficial del INDEC |

**Inactividad:** las versiones mejoradas traen los dos criterios: 18 a 64 años (toda la edad de trabajar) y 25 a 54 (la franja de Wisconsin), cada uno en total, mujeres, varones y densidad. La versión Wisconsin conserva solo su definición para poder compararla con el estudio. En 2010 las dos franjas salen del censo completo (REDATAM). En el departamento Goya la inactividad de 18 a 64 es 34,9% (mujeres 49,5%, varones 18,7%). La muestra del cuestionario ampliado da 41,1%: la diferencia de unos 6 puntos se repite en 25 a 54 (29,9% contra 35,7%), así que viene de cómo cada cuestionario clasifica la actividad. Para 2010 se usa el censo completo.

## Ampliaciones

| Tema | Script | Contenido |
|---|---|---|
| Migración | `migracion.py` | Quiénes se fueron de Goya y quiénes llegaron (2005-2010 y 2017-2022): edad, sexo, educación, NBI, destinos y orígenes |
| Escuelas | `accesibilidad_escolar.py`, `mapas_escolares.py` | Distancia por calles y caminos desde cada vivienda a la primaria y a la secundaria, y no asistencia |
| Salud pública | `accesibilidad_salud.py`, `mapas_salud.py` | Distancia al Hospital Regional, a los centros con atención diaria y a las salas; población sin cobertura |
| Social | `analisis_social.py`, `mapas_social.py` | Informalidad, ramas de actividad, jubilaciones, privación material, tenencia, internet, maternidad adolescente, evolución 2010-2022 por zona, crecimiento y tipología de radios |

## Orden de ejecución (desde la raíz del repositorio, con `MUNICIPIO=goya` o sin la variable)

```
NBI_HOGAR=1 python src/replica_wisconsin.py 2010
NBI_HOGAR=1 python src/replica_wisconsin.py 2022
python src/radios2010_completo.py
python src/mapas_wisconsin.py 2010 salidas/goya/radios2010_completo.csv data/goya/cartografia/radios2010/radios2010_goya.shp salidas/goya/Atlas_2010_metodo_Wisconsin.pdf
python src/mapas_wisconsin.py 2022 salidas/goya/radios2022.csv data/goya/cartografia/radios2010/radios2010_goya.shp salidas/goya/Atlas_2022_comparable_2010.pdf data/goya/cartografia/radios2022/radios2022_goya.shp
RADIOS=salidas/goya/radios2010_completo.csv python src/mapas_goya.py 2010 data/goya/cartografia/radios2010/radios2010_goya.shp salidas/goya/Atlas_2010_metodo_mejorado.pdf
python src/mapas_goya.py 2022 data/goya/cartografia/radios2022/radios2022_goya.shp salidas/goya/Atlas_2022_metodo_nuevo.pdf LINK
python src/migracion.py
python src/accesibilidad_escolar.py data/goya/escuelas data/goya/escuelas/padron_padron_corrientes.csv data/goya/construcciones/goya_edificios2.csv
python src/mapas_escolares.py
python src/analisis_social.py && python src/mapas_social.py
python src/accesibilidad_salud.py && python src/mapas_salud.py
```

## Datos

- **Censos:** microdatos REDATAM convertidos a CSV, [pachadotdev/redatam-microdata](https://github.com/pachadotdev/redatam-microdata), release 2.0.2 (`data/censo_raw/ARG2010.zip` y `ARG2022.zip`, no incluidos por tamaño). El microdato 2010 es el cuestionario ampliado, que en la ciudad es una muestra.
- **Censo 2010 completo por radio:** tablas del REDATAM en línea del INDEC (`data/goya/redatam2010/`, bajadas con `colab/redatam2010_goya_colab.py`).
- **Cartografía:** radios 2010 y 2022 del CONICET (`data/goya/cartografia/`, solo Goya); calles, rutas, agua y referencias de OpenStreetMap (`data/goya/osm/`).
- **Escuelas:** padrón oficial 2026 del Ministerio de Educación, API Georef y OpenStreetMap (`data/goya/escuelas/`).
- **Salud:** REFES 2024 del Ministerio de Salud, solo efectores públicos (`data/goya/salud/`).
- **Construcciones:** Overture Maps (Google Open Buildings, Microsoft y OpenStreetMap), `data/goya/construcciones/`.
- Las celdas de Colab de `colab/` bajan lo que no se puede descargar directamente.

## Resultados principales

- **La réplica 2010 coincide con Wisconsin**, salvo tres errores de copiado del estudio y la subsistencia (2,15 contra 2,6).
- **Hogares con NBI en la ciudad:** 15,3% en 2010 y 12,1% en 2022.
- **Migración:** entre 2005 y 2010 se fueron unas 5.200 personas, sobre todo jóvenes, a Rosario y al Gran Buenos Aires. Las que llegan tienen más educación que la población que no se movió.
- **Escuelas:** entre los jóvenes de 13 a 17 que viven a más de 10 km de una secundaria, el 37% no asiste.
- **Salud:** el 8,6% de la población vive a más de 10 km de un centro público con atención diaria.
- **Inactividad de 18 a 64 años:** 41% en 2010 (muestra) y 36% en 2022; en mujeres, 56% y 47%.

Las tablas están en `salidas/goya/` y los atlas en PDF, en `atlas/goya/`:

| Archivo | Contenido |
|---|---|
| `Atlas_2010_metodo_Wisconsin.pdf` | 2010 con el método del estudio (99 páginas) |
| `Atlas_2022_comparable_2010.pdf` | 2022 en la geografía y con los cortes de 2010 (88 páginas) |
| `Atlas_2010_metodo_mejorado.pdf` | 2010 por radio, método mejorado (112 páginas; inactividad 18-64 y 25-54 del censo completo) |
| `Atlas_2022_metodo_nuevo.pdf` | 2022 por radio, método nuevo, inactividad 18-64 y 25-54 (94 páginas) |
| `Comparacion_mapas_Wisconsin_vs_replica_2010.pdf` | Mapas del estudio al lado de la réplica |
| `Mapas_Goya_comparados_2010_2022.pdf` | 2010 y 2022 lado a lado, misma escala |
| `Atlas_escolar_Goya_2022.pdf` | Distancia a las escuelas y no asistencia |
| `Atlas_social_Goya.pdf` | Trabajo, jubilaciones, hábitat, evolución por zona y tipología |
| `Atlas_salud_publica_Goya.pdf` | Acceso a la salud pública |
