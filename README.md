# Goya en los censos 2010 y 2022: réplica del estudio de Wisconsin y ampliaciones

Lic. Santiago Martínez Soler

Réplica del estudio "Mapas y Estadísticas de Goya" (Municipalidad de Goya y Universidad de Wisconsin-Madison, 2015, sobre el censo 2010) y su actualización con el censo 2022. Se agregan migración, acceso a la escuela y a la salud pública, trabajo, jubilaciones, hábitat y una tipología de barrios.

## Cuatro versiones del atlas

| Versión | Script | Qué es |
|---|---|---|
| 2010, método Wisconsin | `mapas_wisconsin.py 2010` | Censo 2010 completo con las mismas unidades, cortes y definiciones del estudio |
| 2010, método mejorado | `mapas_goya.py 2010` | Todo por radio, clases por quintiles, errores del estudio corregidos |
| 2022, comparable con 2010 | `mapas_wisconsin.py 2022` | Censo 2022 llevado a la geografía 2010 y con los cortes de Wisconsin |
| 2022, método nuevo | `mapas_goya.py 2022` | Geografía 2022 propia y NBI oficial del INDEC |

**Inactividad:** en las versiones mejoradas se mide sobre la población de 18 a 64 años (total, mujeres y varones). La versión Wisconsin conserva su definición (25 a 54 años sobre la población total) para poder compararla con el estudio.

## Ampliaciones

| Tema | Script | Contenido |
|---|---|---|
| Migración | `migracion.py` | Quiénes se fueron de Goya y quiénes llegaron (2005-2010 y 2017-2022): edad, sexo, educación, NBI, destinos y orígenes |
| Escuelas | `accesibilidad_escolar.py`, `mapas_escolares.py` | Distancia por calles y caminos desde cada vivienda a la primaria y a la secundaria, y no asistencia |
| Salud pública | `accesibilidad_salud.py`, `mapas_salud.py` | Distancia al Hospital Regional, a los centros con atención diaria y a las salas; población sin cobertura |
| Social | `analisis_social.py`, `mapas_social.py` | Informalidad, ramas de actividad, jubilaciones, privación material, tenencia, internet, maternidad adolescente, evolución 2010-2022 por zona, crecimiento y tipología de radios |

## Orden de ejecución (desde la raíz del repositorio)

```
NBI_HOGAR=1 python src/replica_wisconsin.py 2010
NBI_HOGAR=1 python src/replica_wisconsin.py 2022
python src/radios2010_completo.py
python src/mapas_wisconsin.py 2010 salidas/radios2010_completo.csv data/cartografia/radios2010/radios2010_goya.shp salidas/Atlas_2010_metodo_Wisconsin.pdf
python src/mapas_wisconsin.py 2022 salidas/radios2022.csv data/cartografia/radios2010/radios2010_goya.shp salidas/Atlas_2022_comparable_2010.pdf data/cartografia/radios2022/radios2022_goya.shp
RADIOS=salidas/radios2010_completo.csv python src/mapas_goya.py 2010 data/cartografia/radios2010/radios2010_goya.shp salidas/Atlas_2010_metodo_mejorado.pdf
python src/mapas_goya.py 2022 data/cartografia/radios2022/radios2022_goya.shp salidas/Atlas_2022_metodo_nuevo.pdf LINK
python src/migracion.py
python src/accesibilidad_escolar.py data/escuelas data/escuelas/padron_padron_corrientes.csv data/construcciones/goya_edificios2.csv
python src/mapas_escolares.py
python src/analisis_social.py && python src/mapas_social.py
python src/accesibilidad_salud.py && python src/mapas_salud.py
```

## Datos

- **Censos:** microdatos REDATAM convertidos a CSV, [pachadotdev/redatam-microdata](https://github.com/pachadotdev/redatam-microdata), release 2.0.2 (`data/censo_raw/ARG2010.zip` y `ARG2022.zip`, no incluidos por tamaño). El microdato 2010 es el cuestionario ampliado, que en la ciudad es una muestra.
- **Censo 2010 completo por radio:** tablas del REDATAM en línea del INDEC (`data/redatam2010/`, bajadas con `colab/redatam2010_goya_colab.py`).
- **Cartografía:** radios 2010 y 2022 del CONICET (`data/cartografia/`, solo Goya); calles, rutas, agua y referencias de OpenStreetMap (`data/osm/`).
- **Escuelas:** padrón oficial 2026 del Ministerio de Educación, API Georef y OpenStreetMap (`data/escuelas/`).
- **Salud:** REFES 2024 del Ministerio de Salud, solo efectores públicos (`data/salud/`).
- **Construcciones:** Overture Maps (Google Open Buildings, Microsoft y OpenStreetMap), `data/construcciones/`.
- Las celdas de Colab de `colab/` bajan lo que no se puede descargar directamente.

## Resultados principales

- **La réplica 2010 coincide con Wisconsin**, salvo tres errores de copiado del estudio y la subsistencia (2,15 contra 2,6).
- **Hogares con NBI en la ciudad:** 15,3% en 2010 y 12,1% en 2022.
- **Migración:** entre 2005 y 2010 se fueron unas 5.200 personas, sobre todo jóvenes, a Rosario y al Gran Buenos Aires. Las que llegan tienen más educación que la población que no se movió.
- **Escuelas:** entre los jóvenes de 13 a 17 que viven a más de 10 km de una secundaria, el 37% no asiste.
- **Salud:** el 8,6% de la población vive a más de 10 km de un centro público con atención diaria.
- **Inactividad de 18 a 64 años:** 41% en 2010 (muestra) y 36% en 2022; en mujeres, 56% y 47%.

Las tablas están en `salidas/`. Los atlas en PDF pesan alrededor de 30 MB cada uno y se publican como archivos de la versión (Releases), no dentro del repositorio.
