"""Informes y editoriales. Cada uno es un archivo de texto en la carpeta publicaciones."""

import re
import tomllib
import unicodedata
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlsplit

from markdown import markdown

PUBLICACIONES = Path(__file__).resolve().parent / "publicaciones"
RESALTADO = re.compile(r"==(?=\S)([^=\n]+?)(?<=\S)==")  # ==texto== pasa el resaltador.
TIPOS = {"informes": "Informe", "editoriales": "Editorial"}


def enlace_valido(enlace):
    if not isinstance(enlace, str) or any(c.isspace() for c in enlace):
        return False
    url = urlsplit(enlace)
    return url.scheme == "https" and bool(url.hostname) and url.username is None and url.password is None


def leer(ruta):
    # «utf-8-sig» acepta los archivos que guarda el Bloc de notas de Windows.
    entrada = tomllib.loads(ruta.read_text(encoding="utf-8-sig"))
    for clave in ("titulo", "bajada", "texto"):
        if not isinstance(entrada.get(clave), str) or not entrada[clave].strip():
            raise ValueError(f"falta el campo «{clave}»")
    dia = entrada.get("fecha")
    if type(dia) is not date:
        try:
            dia = date.fromisoformat(str(dia))
        except ValueError:
            raise ValueError("la fecha tiene que ser AAAA-MM-DD") from None
    if entrada.get("pdf") and not enlace_valido(entrada["pdf"]):
        raise ValueError("el enlace al PDF tiene que empezar con https://")
    if not isinstance(entrada.get("fuentes", []), list):
        raise ValueError("se espera una lista de fuentes")
    for fuente in entrada.get("fuentes", []):
        if (not isinstance(fuente, dict) or not enlace_valido(fuente.get("url"))
                or not isinstance(fuente.get("nombre"), str) or not fuente["nombre"].strip()):
            raise ValueError("cada fuente necesita un nombre y un enlace https://")

    semanal = entrada.get("serie") == "semanal"
    if semanal:
        cierre = datetime.strptime(str(entrada.get("corte", "")), "%Y-%m-%d %H:%M")
        if cierre.strftime("%Y-%m-%d %H:%M") != entrada["corte"]:
            raise ValueError("Usá el formato AAAA-MM-DD HH:MM para el cierre.")
        if cierre.date() > dia or not entrada.get("fuentes") or ruta.stem != f"semana-{dia.isoformat()}":
            raise ValueError("Revisá la fecha, el cierre y las fuentes del informe semanal.")
        if "<" in entrada["texto"] or "](" in entrada["texto"]:
            raise ValueError("El informe semanal admite texto y subtítulos. Usá el apartado de fuentes para los enlaces.")
    nombre = unicodedata.normalize("NFKD", ruta.stem).encode("ascii", "ignore").decode().lower()
    return {**entrada, "fecha": dia.isoformat(), "seccion": ruta.parent.name,
            "tipo": "La semana en los medios" if semanal else TIPOS[ruta.parent.name],
            "id": re.sub(r"[^a-z0-9]+", "-", nombre).strip("-") or "sin-nombre",
            "html": RESALTADO.sub(r"<mark>\1</mark>", markdown(entrada["texto"].strip(), extensions=["tables"]))}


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
            if muestras and entrada.get("serie") == "semanal":
                continue  # No mezclar una semana real con la agenda ficticia de demostración.
            if muestras or not entrada.get("muestra"):
                entradas.append(entrada)
    propias = {e["seccion"] for e in entradas if not e.get("muestra")}
    entradas = [e for e in entradas if not (e.get("muestra") and e["seccion"] in propias)]
    return sorted(entradas, key=lambda e: (e["fecha"], e["id"]), reverse=True), avisos
