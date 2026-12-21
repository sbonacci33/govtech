"""Crea una edición HTML autónoma para leer en el navegador sin instalar Flask."""

import base64
import mimetypes
import re
from pathlib import Path

from flask import render_template

from app import BASE, create_app, edicion_actual
from lecturas import publicaciones


def incrustar(ruta):
    archivo = BASE / ruta
    tipo = mimetypes.guess_type(archivo.name)[0] or "application/octet-stream"
    contenido = base64.b64encode(archivo.read_bytes()).decode("ascii")
    return f"data:{tipo};base64,{contenido}"


def exportar(destino):
    datos, _ = edicion_actual(None)
    css = (BASE / "static/estilos.css").read_text(encoding="utf-8")
    css = re.sub(r'url\("([^"]+)"\)', lambda m: 'url("' + incrustar("static/" + m[1]) + '")', css)
    licencias = [p.read_text(encoding="utf-8") for p in sorted((BASE / "static/fonts").glob("*OFL.txt"))]
    js = (BASE / "static/agenda.js").read_text(encoding="utf-8")

    with create_app().app_context():
        html = render_template(
            "index.html", datos=datos, cortes=[datos["corte"]],
            estilos=css + "\n/*\n" + "\n".join(licencias) + "\n*/",
            interacciones=js, icono=incrustar("static/marca.svg"), **publicaciones(),
        )
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(html, encoding="utf-8")


if __name__ == "__main__":
    archivo = Path("dist/Sintesis_Cordoba.html")
    exportar(archivo)
    print("Edición guardada en", archivo)
