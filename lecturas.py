"""Informes y editoriales. Cada uno es un archivo de texto en la carpeta publicaciones."""

import re
import tomllib
import unicodedata
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from markdown import markdown

PUBLICACIONES = Path(__file__).resolve().parent / "publicaciones"
TIPOS = {"informes": "Informe", "editoriales": "Editorial"}


def enlace_valido(enlace):
    url = urlsplit(enlace)
    return url.scheme == "https" and url.hostname and not url.username and not url.password


def leer(ruta):
    # «utf-8-sig» acepta los archivos que guarda el Bloc de notas de Windows.
    entrada = tomllib.loads(ruta.read_text(encoding="utf-8-sig"))
    for clave in ("titulo", "bajada", "texto"):
        if not str(entrada.get(clave, "")).strip():
            raise ValueError(f"falta el campo «{clave}»")
    dia = entrada.get("fecha")
    if type(dia) is not date:
        try:
            dia = date.fromisoformat(str(dia))
        except ValueError:
            raise ValueError("la fecha tiene que ser AAAA-MM-DD") from None
    if entrada.get("pdf") and not enlace_valido(entrada["pdf"]):
        raise ValueError("el enlace al PDF tiene que empezar con https://")
    for fuente in entrada.get("fuentes", []):
        if not enlace_valido(fuente.get("url", "")) or not fuente.get("nombre", "").strip():
            raise ValueError("cada fuente necesita un nombre y un enlace https://")

    nombre = unicodedata.normalize("NFKD", ruta.stem).encode("ascii", "ignore").decode().lower()
    return {**entrada, "fecha": dia.isoformat(), "seccion": ruta.parent.name,
            "tipo": TIPOS[ruta.parent.name],
            "id": re.sub(r"[^a-z0-9]+", "-", nombre).strip("-") or "sin-nombre",
            "html": markdown(entrada["texto"].strip(), extensions=["tables"])}


def publicaciones(muestras, raiz=PUBLICACIONES):
    """Devuelve las piezas, de la más nueva a la más vieja, y los avisos de las que no se pueden leer.

    Los textos de muestra acompañan a los datos de muestra. Con datos reales quedan ocultos.
    """
    entradas, avisos = [], []
    for seccion in TIPOS:
        for ruta in sorted((raiz / seccion).glob("*.toml")):
            try:
                entrada = leer(ruta)
            except (ValueError, OSError) as error:  # TOMLDecodeError es un ValueError.
                avisos.append(f"{seccion}/{ruta.name}: {error}")
                continue
            if muestras or not entrada.get("muestra"):
                entradas.append(entrada)
    propias = {e["seccion"] for e in entradas if not e.get("muestra")}
    entradas = [e for e in entradas if not (e.get("muestra") and e["seccion"] in propias)]
    return sorted(entradas, key=lambda e: (e["fecha"], e["id"]), reverse=True), avisos
