"""Genera static/dibujos: modelos en 3D pasados por una trama de puntos, como una foto impresa en un diario.

No forma parte de la web ni de sus pruebas. Necesita, en esta carpeta, «npm install three», y además
«pip install playwright pillow numpy» con un navegador Chromium. Se corre con «python ilustraciones/hacer.py».
"""
import base64
import functools
import http.server
import io
import os
import sys
import threading
from pathlib import Path

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parent.parent
PASO = 12  # Distancia entre puntos, en píxeles del original de 1600 x 1200.


def tramar(imagen):
    """Negro y blanco con fondo transparente: el color lo pone la sección en estilos.css."""
    datos = np.asarray(imagen).astype(float) / 255
    luz, opaco = datos[..., :3].mean(2), datos[..., 3]
    y, x = np.mgrid[0:luz.shape[0], 0:luz.shape[1]]
    u, v = (x + y) / 2 ** .5 / PASO, (y - x) / 2 ** .5 / PASO
    umbral = (np.cos(2 * np.pi * u) + np.cos(2 * np.pi * v) + 2) / 4
    oscuro = np.clip((1 - luz) * 1.12 - .06, 0, 1) * opaco
    tinta = np.clip((oscuro - (1 - umbral) * .98 - .01) * 6 + .5, 0, 1)
    solido = np.clip((opaco - .8) * 12, 0, 1)  # La sombra del piso deja ver el color del fondo.
    gris = np.clip(np.repeat((255 * (1 - tinta))[..., None], 3, 2), 12, 244)
    return Image.fromarray(np.dstack([gris, 255 * np.maximum(tinta, solido)]).astype("uint8"))


if __name__ == "__main__":
    atender = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(RAIZ))
    servidor = http.server.ThreadingHTTPServer(("127.0.0.1", 0), atender)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        navegador = p.chromium.launch(executable_path=os.getenv("CHROMIUM"),
                                      args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        pagina = navegador.new_page()
        pagina.goto(f"http://127.0.0.1:{servidor.server_port}/ilustraciones/escena.html")
        pagina.wait_for_function("window.listo")
        for nombre in sys.argv[1:] or pagina.evaluate("nombres"):
            datos = base64.b64decode(pagina.evaluate("n => hacer(n)", nombre).split(",")[1])
            dibujo = tramar(Image.open(io.BytesIO(datos)).convert("RGBA")).resize((1200, 900), Image.LANCZOS)
            dibujo.quantize(24, method=2).save(RAIZ / "static" / "dibujos" / f"{nombre}.png", optimize=True)
        navegador.close()
