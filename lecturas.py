"""Los informes y editoriales son independientes de los cortes de prensa."""

import re
import tomllib
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

PUBLICACIONES = Path(__file__).resolve().parent / "publicaciones"


def enlace_valido(enlace):
    url = urlsplit(enlace)
    return url.scheme == "https" and url.hostname and not url.username and not url.password


def leer_texto(ruta):
    with ruta.open("rb") as archivo:
        entrada = tomllib.load(archivo)

    if not re.fullmatch(r"[a-z0-9-]+", ruta.stem):
        raise ValueError(f"Revisá el nombre de archivo de {ruta}.")
    if type(entrada["fecha"]) is not date:
        raise ValueError(f"Escribí la fecha sin comillas en {ruta}.")
    for clave in ("titulo", "bajada", "texto"):
        if not entrada[clave].strip():
            raise ValueError(f"Falta {clave} en {ruta}.")
    if "pdf" in entrada and not enlace_valido(entrada["pdf"]):
        raise ValueError(f"Revisá el enlace al PDF en {ruta}.")
    for fuente in entrada.get("fuentes", []):
        if not enlace_valido(fuente["url"]) or not fuente["nombre"].strip():
            raise ValueError(f"Revisá las fuentes de {ruta}.")

    entrada["id"] = f"{ruta.parent.name}-{ruta.stem}"
    entrada["fecha"] = entrada["fecha"].isoformat()
    entrada["parrafos"] = [p.strip() for p in entrada["texto"].split("\n\n") if p.strip()]
    return entrada


def archivo(seccion, raiz=PUBLICACIONES):
    """Una primera publicación propia reemplaza las muestras de esa sección."""
    entradas = [leer_texto(ruta) for ruta in (raiz / seccion).glob("*.toml")]
    propias = [item for item in entradas if not item.get("muestra")]
    return sorted(propias or entradas, key=lambda item: (item["fecha"], item["id"]), reverse=True)


def publicaciones():
    return {nombre: archivo(nombre) for nombre in ("informes", "editoriales")}
