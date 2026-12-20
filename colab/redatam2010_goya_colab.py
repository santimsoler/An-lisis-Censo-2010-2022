# ===== CENSO 2010 COMPLETO (CPV2010B, INDEC) - GOYA POR RADIO =====
# Pegar todo en UNA celda de Colab y ejecutar. Al final baja redatam2010_goya.zip
!pip -q install playwright pandas lxml html5lib
!playwright install --with-deps chromium > /dev/null

import pandas as pd, io, os, json
from playwright.async_api import async_playwright
os.makedirs("redatam2010", exist_ok=True)

URL_PROG = "https://redatam.indec.gob.ar/argbin/RpWebStats.exe/CmdSet?BASE=CPV2010B&ITEM=PROGRED&lang=ESP"


def programa(variable, universo=None):
    l = ["RUNDEF Job", "    SELECTION INLINE,", "     DPTO 18070"]
    if universo:
        l.append("    UNIVERSE " + universo)
    l += ["", "TABLE TABLE1", "    AS AREALIST", "    OF RADIO, " + variable]
    return "\n".join(l)


async def correr(prog, nombre, esperar=180):
    async with async_playwright() as p:
        nav = await p.chromium.launch()
        pag = await nav.new_page()
        await pag.goto(URL_PROG, timeout=120000)
        await pag.wait_for_timeout(4000)
        caja = None
        for fr in pag.frames:
            if await fr.locator("textarea").count():
                caja = fr
                break
        if caja is None:
            await pag.screenshot(path="redatam2010/" + nombre + "_sin_caja.png", full_page=True)
            open("redatam2010/" + nombre + "_pagina.html", "w").write(await pag.content())
            await nav.close()
            raise RuntimeError("No encontre la caja del programa")
        await caja.locator("textarea").first.fill(prog)
        await caja.locator("input[type=submit], button, input[name=SUBMIT]").first.click()
        tablas = []
        for _ in range(esperar // 5):
            await pag.wait_for_timeout(5000)
            for fr in pag.frames:
                try:
                    h = await fr.content()
                except Exception:
                    continue
                if "Descargar" in h or h.count("<tr") > 20:
                    try:
                        tablas += [t for t in pd.read_html(io.StringIO(h)) if len(t) > 5]
                    except ValueError:
                        pass
            if tablas:
                break
        todo = "\n".join([await fr.content() for fr in pag.frames])
        open("redatam2010/" + nombre + ".html", "w").write(todo)
        await pag.screenshot(path="redatam2010/" + nombre + ".png", full_page=True)
        await nav.close()
    if not tablas:
        raise RuntimeError("Sin tabla de resultado")
    t = max(tablas, key=len)
    t.to_csv("redatam2010/" + nombre + ".csv", index=False)
    return t


consultas = {
    "algunbi": ("HOGAR.ALGUNBI", None),
    "nbi1_vivienda": ("HOGAR.NBI1", None),
    "nbi2_sanitarias": ("HOGAR.NBI2", None),
    "nbi3_hacinamiento": ("HOGAR.NBI3", None),
    "nbi4_escolar": ("HOGAR.NBI4", None),
    "nbi5_subsistencia": ("HOGAR.NBI5", None),
    "conexiones": ("HOGAR.HINCALSERV", None),
    "hacinamiento_agrupado": ("HOGAR.INDHAC", None),
    "agua_tenencia": ("HOGAR.H1308", None),
    "agua_procedencia": ("HOGAR.H1409", None),
    "bano": ("HOGAR.H1510", None),
    "desague": ("HOGAR.H1712", None),
    "heladera": ("HOGAR.H2819A", None),
    "computadora": ("HOGAR.H2819B", None),
    "celular": ("HOGAR.H2819C", None),
    "personas_hogar": ("HOGAR.TOTPERS", None),
    "tipo_vivienda": ("HOGAR.HV01", None),
    "hogares_por_vivienda": ("VIVIENDA.TOTHOG", None),
    "recoleccion": ("VIVIENDA.CC7", None),
    "transporte": ("VIVIENDA.CC8", None),
    "pavimento": ("VIVIENDA.CC13", None),
    "boca_tormenta": ("VIVIENDA.CC14", None),
    "alumbrado": ("VIVIENDA.CC15", None),
    "sexo": ("PERSONA.P02", None),
    "edad_quinquenal": ("PERSONA.EDADQUI", None),
    "edad_quinq_varones": ("PERSONA.EDADQUI", "PERSONA.P02 = 1"),
    "condact": ("PERSONA.CONDACT", "PERSONA.P03 >= 14"),
    "condact_varones": ("PERSONA.CONDACT", "PERSONA.P03 >= 14 AND PERSONA.P02 = 1"),
    "condact_mujeres": ("PERSONA.CONDACT", "PERSONA.P03 >= 14 AND PERSONA.P02 = 2"),
    "condact_20a24": ("PERSONA.CONDACT", "PERSONA.P03 >= 20 AND PERSONA.P03 <= 24"),
    "condact_25a29": ("PERSONA.CONDACT", "PERSONA.P03 >= 25 AND PERSONA.P03 <= 29"),
    "condact_30a34": ("PERSONA.CONDACT", "PERSONA.P03 >= 30 AND PERSONA.P03 <= 34"),
    "condact_25a54": ("PERSONA.CONDACT", "PERSONA.P03 >= 25 AND PERSONA.P03 <= 54"),
    "alfabetismo_10mas": ("PERSONA.P07", "PERSONA.P03 >= 10"),
    "asistencia_5a9": ("PERSONA.P08", "PERSONA.P03 >= 5 AND PERSONA.P03 <= 9"),
    "asistencia_10a14": ("PERSONA.P08", "PERSONA.P03 >= 10 AND PERSONA.P03 <= 14"),
    "nivel_20a29": ("PERSONA.P09", "PERSONA.P03 >= 20 AND PERSONA.P03 <= 29"),
    "completo_20a29": ("PERSONA.P10", "PERSONA.P03 >= 20 AND PERSONA.P03 <= 29"),
    "computadora_3mas": ("PERSONA.P12", "PERSONA.P03 >= 3"),
}

# 1) prueba con una sola variable
t = await correr(programa("HOGAR.NBI1"), "prueba_nbi1")
print("PRUEBA OK", t.shape)
print(t.head(10).to_string())

# 2) todas las consultas (si se corta, volver a ejecutar: saltea las ya bajadas)
fallas = {}
for nombre, (var, univ) in consultas.items():
    if os.path.exists("redatam2010/" + nombre + ".csv"):
        print("ya estaba", nombre)
        continue
    try:
        t = await correr(programa(var, univ), nombre)
        print("OK ", nombre, t.shape)
    except Exception as e:
        fallas[nombre] = str(e)[:200]
        print("ERR", nombre, fallas[nombre])
with open("redatam2010/fallas.json", "w") as f:
    json.dump(fallas, f, indent=1)

!zip -qr redatam2010_goya.zip redatam2010
from google.colab import files
files.download("redatam2010_goya.zip")
print("FIN")
