# Análisis de los censos 2010 y 2022 por municipio — Corrientes

Lic. Santiago Martínez Soler

Atlas y estadísticas de los censos 2010 y 2022 con el detalle de cada radio censal. Empieza por **Goya**: réplica exacta del estudio "Mapas y Estadísticas de Goya" (Municipalidad de Goya, AGENPRO y Universidad de Wisconsin-Madison, 2015, sobre el censo 2010) y su actualización con el censo 2022. Después se extiende a los **25 departamentos de Corrientes**, a cada una de sus ciudades y al total provincial, con ampliaciones sobre migración, educación, salud, trabajo, hábitat, segregación, riesgo hídrico y crecimiento urbano.

La misma metodología, con el código preparado para cualquier provincia, está aplicada a La Rioja en [Analisis-La-Rioja-Censo-2010-2022](https://github.com/santimsoler/Analisis-La-Rioja-Censo-2010-2022).

## Cómo ver los resultados

- **Visor interactivo:** https://santimsoler.github.io/An-lisis-Censo-2010-2022/visor/
  - **Censo 2022 y censo 2010:** se cambia de censo arriba; cada uno con su propia geografía de radios. 2022 tiene 51 indicadores; 2010, 16: los comparables (NBI, hacinamiento, agua, cloaca, computadora, secundario, desocupación, inactividad, edades, densidad, bolsones y zonas) y el crecimiento de población y hogares 2010-2022 de la ciudad principal de cada departamento.
  - **Tema e indicador:** primero se elige el tema y después el indicador. Temas: población, hogares y vivienda, educación, trabajo (informalidad, inactividad 18-64 y 25-54, ocho ramas), salud y protección, migración (llegados en los últimos 5 años, de otra provincia, del exterior, nacidos fuera de Corrientes), economía (empleo formal privado cercano y comercios), territorio (altura sobre el agua y construcciones expuestas) y tipologías (tipología social, NBI alto lejos de la oferta pública, bolsones de pobreza LISA, NBI alto con poco empleo formal cerca y zona de la ciudad desde la plaza principal).
  - **Capas de puntos:** escuelas primarias y secundarias, centros de salud públicos y empresas formales del CEP XXI (por tamaño), además de ríos, rutas, calles, nombres de localidades y tres mapas base.
  - **Número de radio:** se muestra sobre el mapa desde zoom 13, como en los planos.
  - **Tablas:** el botón "Tablas" abre la ficha del departamento y de la ciudad elegidos (economía, migración, acceso a escuelas y salud, segregación, expansión y riesgo) y dos tablas comparativas que se ordenan tocando el encabezado: los 25 departamentos y las 44 ciudades. Tocando una fila, el mapa va a ese lugar.
- **Atlas en PDF:** `atlas/<departamento>/` (por ejemplo `atlas/esquina/`), `atlas/goya/` y `atlas/provincias/18/` para el total provincial.
- **Tablas:** `salidas/<departamento>/` y `salidas/provincias/18/`.

## Qué hay en cada departamento

Cada atlas tiene primero las páginas del departamento entero y después las de cada **área urbana** que vale la pena mapear: localidades del censo 2022 con 2.000 habitantes o más y al menos 3 radios. Son 44 en la provincia (por ejemplo, en Concepción, Santa Rosa y Concepción del Yaguareté Corá; en San Miguel, San Miguel y Loreto). En Corrientes cada municipio es independiente: no se habla de cabecera del departamento.

| Archivo en `atlas/<departamento>/` | Contenido |
|---|---|
| `Atlas_<dpto>_2010_metodo_mejorado.pdf` | Censo 2010 por radio con el método mejorado |
| `Atlas_<dpto>_2022_comparable_2010.pdf` | Censo 2022 llevado a la geografía y a los cortes de 2010 |
| `Atlas_<dpto>_2022_metodo_nuevo.pdf` | Censo 2022 por radio, geografía 2022 y NBI oficial del INDEC |
| `Mapas_<dpto>_comparados_2010_2022.pdf` | 2010 y 2022 lado a lado, con la misma escala |
| `Atlas_social_<dpto>.pdf` | Informalidad, ramas de actividad, jubilaciones, cobertura de salud, privación, tenencia, internet, maternidad adolescente, crecimiento y tipología de radios |
| `Atlas_escolar_<dpto>_2022.pdf` | Distancia por calles a la primaria y a la secundaria, y no asistencia |
| `Fichas_municipales_<dpto>.pdf` | Una página por municipio: indicadores 2010 y 2022, variación, empleo formal y comercios 2022, su área urbana, el departamento y la provincia |
| `Planos_radios_<dpto>_2022.pdf` | Plano de cada ciudad con el número de cada radio sobre las calles y la tabla de valores por radio |
| `Segregacion_<dpto>.pdf` | Segregación de la pobreza estructural 2010 y 2022: disimilitud, Moran y bolsones |
| `Carencias_y_oferta_<dpto>.pdf` | Radios con NBI alto lejos de un centro de salud público o de una secundaria |
| `Riesgo_hidrico_y_expansion_<dpto>.pdf` | Altura sobre el nivel del agua y crecimiento de la mancha urbana 2010-2020 |
| `Economia_<dpto>.pdf` | Empleo privado registrado, empresas y exportadoras, ramas, depósitos y préstamos (índice provincia = 100); por ciudad, empleo formal cercano, comercios y servicios, y radios con NBI alto y poco empleo cerca |

Para el total provincial (`atlas/provincias/18/`): las cuatro versiones del atlas por radio, el atlas por departamento, las fichas de los 74 municipios y la segregación de las 44 ciudades.

## Goya

Además de lo anterior, Goya tiene:

| Archivo en `atlas/goya/` | Contenido |
|---|---|
| `Atlas_2010_metodo_Wisconsin.pdf` | Réplica exacta del estudio de 2015: mismas unidades, cortes y definiciones |
| `Comparacion_mapas_Wisconsin_vs_replica_2010.pdf` | Mapas del estudio al lado de la réplica |
| `Atlas_salud_publica_Goya.pdf` | Distancia al Hospital Regional, a los centros con atención diaria y a las salas |

`salidas/goya/Migracion_Goya_2010_2022.xlsx` detalla quiénes se fueron de Goya y quiénes llegaron (2005-2010 y 2017-2022).

## Cuatro versiones del atlas

| Versión | Script | Qué es |
|---|---|---|
| 2010, método Wisconsin | `mapas_wisconsin.py 2010` | Censo 2010 completo con las mismas unidades, cortes y definiciones del estudio (solo Goya y el total provincial) |
| 2010, método mejorado | `mapas_goya.py 2010` | Todo por radio, clases por quintiles, errores del estudio corregidos |
| 2022, comparable con 2010 | `mapas_wisconsin.py 2022` | Censo 2022 llevado a la geografía 2010 |
| 2022, método nuevo | `mapas_goya.py 2022` | Geografía 2022 propia y NBI oficial del INDEC |

## Resultados principales

**Goya**
- La réplica 2010 coincide con el estudio de Wisconsin, salvo tres errores de copiado del estudio y la subsistencia (2,15 contra 2,6).
- Hogares con NBI en el municipio de Goya: 14,0% en 2010 y 11,1% en 2022; los jóvenes de 20 a 29 con secundario completo pasaron de 40,2% a 53,5%.
- Era en 2010 la ciudad más segregada de la provincia: el 41,7% de sus hogares con NBI tendría que haber cambiado de radio para igualar la mezcla; en 2022, 30,3%. La parte de los hogares con NBI que vive en bolsones bajó de 30,5% a 17,9%.
- Entre 2005 y 2010 se fueron del municipio unas 5.200 personas, sobre todo jóvenes, a Rosario y al Gran Buenos Aires.

**Provincia de Corrientes**

| | 2010 | 2022 |
|---|---|---|
| Hogares con NBI | 15,6% | 11,4% |
| Jóvenes de 20 a 29 con secundario completo o más | 49,9% | 59,4% |
| Inactivos de 18 a 64 | 36,8% | 33,4% |
| Inactivos de 25 a 54 (Wisconsin) | 30,6% | 26,2% |

- **NBI:** bajó en los 25 departamentos. Los más altos en 2022 son Concepción (27,7%), Lavalle (21,4%) y Saladas (20,1%); los más bajos, San Cosme, Itatí y Mercedes (alrededor de 8%).
- **Trabajo (2022):** el 54,7% de los ocupados no aporta a la jubilación (de 47,6% en Santo Tomé a 74% en Lavalle). El 43,8% de la población no tiene obra social, prepaga ni plan estatal.
- **Segregación:** en la ciudad de Corrientes la disimilitud bajó (29,3 a 25,5), pero los bolsones crecieron (de 12,6% a 17,3% de los hogares con NBI); en Esquina pasaron de 10,6% a 20,7%, y en Virasoro concentran un tercio de los hogares con NBI en los dos censos.
- **Escuelas:** el 7,2% de los chicos de 13 a 17 vive a más de 5 km de una secundaria; en General Paz, San Miguel y Empedrado, más del 20%. La inasistencia sube con la distancia: 8% a menos de 1 km, 19% entre 5 y 10 km y 26% a más de 10 km.
- **Salud:** el 8,2% de la población vive a más de 10 km en línea recta de un hospital público. Los departamentos más alejados son General Paz, Berón de Astrada y Esquina.
- **Carencias y oferta:** en las 44 ciudades, 878 hogares con NBI viven en radios con NBI alto lejos de un centro de salud y de una secundaria, y otros 2.114 lejos de una secundaria.
- **Migración:** entre 2005 y 2010, 62.700 personas dejaron su municipio (48.300 a otra provincia), en general la mitad o más de entre 15 y 34 años; los destinos principales fueron Buenos Aires, Santa Fe, Córdoba y Entre Ríos. Entre 2017 y 2022, 28.300 personas dejaron Corrientes por otra provincia.
- **Crecimiento urbano:** las manchas urbanas de las 44 ciudades pasaron de 214 a 225 km² entre 2010 y 2020 (el satélite subestima los barrios de casas bajas y dispersas).
- **Economía (2022):** hay 11 empleos privados registrados cada 100 habitantes de 18 a 64 en la provincia (CEP XXI). Los departamentos con más son Santo Tomé (20,3), Ituzaingó (16,9) y Capital (14,1); los que menos, San Luis del Palmar (1,7), Empedrado (2,5) y Lavalle (3,1). Goya tiene 7,6. El BCRA publica depósitos y préstamos solo de 10 departamentos; en depósitos por habitante, Capital estaba en 156 (provincia = 100) en 2022 y Goya en 112; en septiembre de 2026 Goya aparece en 217, un salto que se repite en los tres trimestres de 2026.
- **Riesgo hídrico:** Concepción del Yaguareté Corá tiene más de la mitad de sus construcciones a menos de 5 m sobre el agua cercana; le siguen 9 de Julio, Loreto y San Cosme.

## Notas metodológicas

**Censo 2010 completo.** El microdato 2010 es el cuestionario ampliado: completo en las localidades de menos de 50.000 habitantes y muestra en Corrientes capital y Goya. Para toda la provincia, el censo completo por radio sale del REDATAM del INDEC (`data/provincias/18/redatam2010/`, 52 tablas; `salidas/provincias/18/radios2010_completo.csv`, 1.632 radios y 992.595 habitantes).

**Inactividad.** Las versiones mejoradas traen los dos criterios: 18 a 64 años (toda la edad de trabajar) y 25 a 54 (la franja de Wisconsin), en total, mujeres, varones y densidad. La versión Wisconsin conserva solo su definición. En el departamento Goya, en 2010, la inactividad de 18 a 64 es 34,9% con el censo completo y 41,1% con la muestra del cuestionario ampliado: la diferencia viene de cómo cada cuestionario clasifica la actividad, y se usa el censo completo.

**Nivel educativo 2022.** Se usa el máximo nivel de instrucción (MNI) del INDEC, no los años de estudio (AESC), que tienen el problema de códigos corregido por De Grande y Salvia en poblaciones.org (marzo de 2026). Quien llegó al terciario o la universidad sin decir si lo terminó figura como "ignorado" en MNI y se cuenta con secundario completo; mueve 0,1 punto el indicador.

**Mapas del departamento (zona rural).** No llevan los servicios de red (agua de red, cloaca, pavimento, alumbrado, recolección, bocas de tormenta, transporte), que solo existen en los ejidos urbanos. Las densidades usan cortes fijos logarítmicos (1, 5, 25, 100, 500 y 2.000 hab/km², proporcionales al grupo) y los porcentajes, quintiles de todos los radios del departamento (`src/escala_rural.py`). Goya conserva los cortes del estudio en sus versiones de réplica.

**Mapas de ciudad.** Calles, ríos y referencias de OpenStreetMap. La cantidad de nombres depende del tamaño de la ciudad: en Corrientes capital, solo las avenidas principales, la Municipalidad y el hospital principal; sin etiquetas superpuestas.

**Centro de cada ciudad y zonas.** El centro de referencia es la plaza principal (`data/provincias/18/centros_urbanos.csv`): en Goya la plaza Mitre y en Corrientes la peatonal Junín; en el resto, la plaza junto a la municipalidad según OpenStreetMap o, si no hay datos, el centro del casco (columna `metodo`, corregible a mano). En el análisis social, la zona Centro son los radios cercanos a ese punto (de 400 m a 1,5 km según la ciudad) y las demás se nombran por su rumbo desde la plaza. Cuando estén los barrios por ordenanza (celda `colab/corrientes_5_barrios_colab.py`) van a reemplazar estas zonas; mientras tanto, solo el atlas social de Goya trae las páginas de zonas.

**Tipología social.** Componentes principales sobre los indicadores sociales de cada radio y k-medias para agruparlos (de "consolidado" a "crítico"). Es relativa a cada departamento.

**Escuelas.** 1.966 escuelas con coordenadas (Georef) y su nivel según el padrón oficial 2026; distancia por calles y caminos de toda la provincia desde cada construcción. Las escuelas que Georef ubica fuera de su localidad se llevan al centro de esa localidad (83 casos).

**Salud pública.** Centros públicos del REFES ubicados por dirección (Georef u OpenStreetMap; 184 de 433 con ubicación válida) más los de OpenStreetMap (`salud_ubicada.py`). Donde se ubica menos del 70% de los centros que el REFES tiene para una localidad, la distancia a la salud no se evalúa: quedan 17 de las 44 ciudades.

**Riesgo hídrico y expansión.** Relieve Copernicus DEM 30 m, agua JRC Global Surface Water 1984-2021 y superficie construida JRC GHSL 2010 y 2020 (`data/provincias/18/satelite/`). El DEM es de superficie (incluye techos y árboles, 2 a 4 m de error): sirve para ver qué barrios son más bajos, no para predecir inundaciones, y las inundaciones por lluvia casi no aparecen como agua en las imágenes.

**Segregación.** Índice de disimilitud entre hogares con y sin NBI, I de Moran y LISA (bolsones de radios con NBI alto rodeados de radios con NBI alto). Moran y LISA solo con 8 radios o más; la disimilitud de los pueblos con pocos radios es poco estable.

**Emigración por municipio.** Ningún censo pregunta la localidad de nacimiento, solo la provincia. El de 2010 registra el municipio donde se vivía en 2005: con eso se ve quiénes se fueron de cada municipio y adónde. El de 2022 solo registra la provincia de 2017, así que la emigración 2017-2022 de cada municipio es una estimación.

## Datos

- **Censos:** microdatos REDATAM convertidos a CSV, [pachadotdev/redatam-microdata](https://github.com/pachadotdev/redatam-microdata), release 2.0.2 (`data/censo_raw/`, no incluidos por tamaño); REDATAM en línea del INDEC para el censo 2010 completo por radio.
- **Cartografía:** radios 2010 y 2022 del CONICET; calles, rutas, agua, plazas y referencias de OpenStreetMap.
- **Escuelas:** padrón oficial 2026 del Ministerio de Educación, API Georef y OpenStreetMap.
- **Salud:** REFES del Ministerio de Salud, solo efectores públicos.
- **Construcciones:** Overture Maps.
- **Satélite:** Copernicus DEM, JRC Global Surface Water y JRC GHSL.
- **Economía:** establecimientos productivos y empleo por departamento y rama del CEP XXI (Ministerio de Economía, 2022; ubicación redondeada a unos 100 m y empleo por tramo, escalado al total oficial de cada departamento); depósitos y préstamos por localidad del BCRA (2010, 2022 y 2026, último trimestre publicado); comercios y servicios de Overture Maps (lugares con confianza de 0,5 o más). Están en `data/provincias/18/economia/`.
- Las celdas de `colab/` bajan lo que no se puede descargar directamente.

## Orden de ejecución

Desde la raíz del repositorio; cada departamento se elige con `MUNICIPIO=<nombre sin tildes ni espacios>` (por ejemplo `pasodeloslibres`, `curuzucuatia`, `capital`; por defecto `goya`).

```
# bases nacionales (radios y hogares de todo el pais)
NBI_HOGAR=1 python src/replica_wisconsin.py 2010
NBI_HOGAR=1 python src/replica_wisconsin.py 2022
# tablas provinciales
python src/resumen_provincia.py && python src/social_provincia.py
python src/fichas_municipales.py && python src/segregacion.py && python src/migracion_localidades.py   # segregacion.py tambien deja los bolsones por radio
python src/salud_ubicada.py && python src/carencia_oferta.py && python src/riesgo_expansion.py
python src/centros_urbanos.py
python src/economia.py                                     # tabla por departamento, indicadores por radio y Economia_<dpto>.pdf
# cada departamento
MUNICIPIO=<dpto> python src/accesibilidad_escolar.py
MUNICIPIO=<dpto> python src/analisis_social.py
MUNICIPIO=<dpto> python src/atlas_departamento.py          # los seis atlas, con sus areas urbanas
MUNICIPIO=<dpto> python src/planos_localidad.py
# visor web
python src/visor_web.py
```

`src/rehacer_paginas_departamento.py` y `src/rehacer_paginas_ciudad.py` rehacen solo las páginas del departamento o de las ciudades de los atlas ya armados.

## Estructura

- `src/`: scripts. `config.py` define los departamentos (se cargan solos de `data/provincias/18/departamentos.csv`); `areas.py`, las áreas urbanas.
- `data/provincias/18/`: insumos provinciales (cartografía, REDATAM 2010, escuelas, salud, construcciones, OpenStreetMap, satélite, áreas urbanas y centros).
- `data/<departamento>/`: OpenStreetMap de cada departamento; `data/goya/`, los insumos propios de Goya.
- `salidas/`: tablas. `atlas/`: PDF.
- `docs/visor/`: visor web (`index.html`; `radios.json` y `radios2010.json` con los indicadores por radio; `puntos.json` con escuelas, salud y empresas; `resumen.json` con las fichas y tablas; `contexto.json` con ríos, rutas, calles y localidades). Lo arma `src/visor_web.py` y necesita antes las salidas de `economia.py`, `segregacion.py`, `riesgo_expansion.py`, `carencia_oferta.py` y `analisis_social.py` de cada departamento.
- `colab/`: celdas de Google Colab para bajar lo que no se descarga directamente.
