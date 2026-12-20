# ===== CELDA COLAB 7: censo 2010 completo (REDATAM INDEC) - condicion de actividad 18 a 64 por radio, Goya =====
!pip -q install playwright pandas lxml html5lib
!playwright install --with-deps chromium > /dev/null

import pandas as pd, io, os, re
from playwright.async_api import async_playwright
os.makedirs("redatam2010_18a64", exist_ok=True)
URL = "https://redatam.indec.gob.ar/argbin/RpWebStats.exe/CmdSet?BASE=CPV2010B&ITEM=PROGRED&lang=ESP"


def programa(variable, universo):
    return "\n".join(["RUNDEF Job", "    SELECTION INLINE,", "     DPTO 18070", "    UNIVERSE " + universo, "",
                      "TABLE TABLE1", "    AS AREALIST", "    OF RADIO, " + variable])


async def boton_ejecutar(fr):
    # el formulario tiene un boton oculto "Regresar": se busca uno VISIBLE que diga ejecutar/procesar/enviar
    for sel in ["input[type=submit]", "input[type=button]", "button"]:
        loc = fr.locator(sel)
        for i in range(await loc.count()):
            b = loc.nth(i)
            txt = ((await b.get_attribute("value")) or (await b.inner_text()) or "").lower()
            if await b.is_visible() and re.search(r"ejecut|proces|enviar|submit|aceptar|run", txt):
                return b
    return None


async def correr(prog, nombre, esperar=240):
    async with async_playwright() as p:
        nav = await p.chromium.launch(); pag = await nav.new_page()
        await pag.goto(URL, timeout=120000); await pag.wait_for_timeout(4000)
        caja = next((fr for fr in pag.frames if await fr.locator("textarea").count()), None)
        if caja is None:
            await nav.close(); raise RuntimeError("No encontre la caja del programa")
        await caja.locator("textarea").first.fill(prog)
        b = await boton_ejecutar(caja)
        if b is not None:
            await b.click()
        else:
            await caja.evaluate("() => document.querySelector('form').submit()")
        tablas = []
        for _ in range(esperar // 5):
            await pag.wait_for_timeout(5000)
            for fr in pag.frames:
                try:
                    h = await fr.content()
                except Exception:
                    continue
                if h.count("<tr") > 20:
                    try:
                        tablas += [t for t in pd.read_html(io.StringIO(h)) if len(t) > 5]
                    except ValueError:
                        pass
            if tablas:
                break
        await nav.close()
    if not tablas:
        raise RuntimeError("Sin tabla de resultado")
    t = max(tablas, key=len); t.to_csv(f"redatam2010_18a64/{nombre}.csv", index=False)
    return t


consultas = {
    "condact_18a64": ("PERSONA.CONDACT", "PERSONA.P03 >= 18 AND PERSONA.P03 <= 64"),
    "condact_18a64_varones": ("PERSONA.CONDACT", "PERSONA.P03 >= 18 AND PERSONA.P03 <= 64 AND PERSONA.P02 = 1"),
    "condact_18a64_mujeres": ("PERSONA.CONDACT", "PERSONA.P03 >= 18 AND PERSONA.P03 <= 64 AND PERSONA.P02 = 2"),
}
for nombre, (var, univ) in consultas.items():
    if os.path.exists(f"redatam2010_18a64/{nombre}.csv"):
        print("ya estaba", nombre); continue
    try:
        t = await correr(programa(var, univ), nombre); print("OK ", nombre, t.shape)
    except Exception as e:
        print("ERR", nombre, str(e)[:200])

!zip -qr redatam2010_18a64.zip redatam2010_18a64
from google.colab import files
try:
    files.download("redatam2010_18a64.zip")
except Exception as e:
    print("Bajalo desde el icono de carpeta:", e)
