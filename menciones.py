"""Menciones por nota de Agenda. Nunca se mezclan las dos bases de comparación."""

import json
import re
from datetime import datetime, timedelta

from hoja import FECHA, palabra

VENTANAS = (3, 7, 15)
# Para apellidos ambiguos exigimos el nombre. Por ejemplo, "el juez" no identifica a Luis Juez.
DIRIGENTES = {
    "Martín Llaryora": "llaryora",
    "Daniel Passerini": "passerini",
    "Miguel Siciliano": "siciliano",
    "Myrian Prunotto": "prunotto",
    "Rodrigo de Loredo": "de loredo",
    "Gabriel Bornoroni": "bornoroni",
    "Luis Juez": "luis juez",
    "Natalia de la Sota": "natalia de la sota",
    "Manuel Calvo": "manuel calvo",
    "Juan Pablo Quinteros": "juan pablo quinteros",
}
PATRONES = {nombre: re.compile(r"\b" + alias + r"\b") for nombre, alias in DIRIGENTES.items()}


def leer_revision(archivo):
    """El respaldo privado tiene una entrada por ID, incluso si no hubo menciones."""
    try:
        datos = json.loads(archivo.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return {}
    if not isinstance(datos, dict):
        raise ValueError("Se esperaba una revisión por nota.")
    for registro in datos.values():
        if not isinstance(registro, dict) or not isinstance(registro.get("url"), str):
            raise ValueError("Falta el enlace de la nota.")
        for campo in ("titular", "texto"):
            if not isinstance(registro.get(campo), list) or not all(
                    isinstance(n, str) for n in registro[campo]):
                raise ValueError("Se esperaba una lista de nombres.")
    return datos


def calcular(datos, dias, revision):
    """El historial ya excluye notas posteriores al último corte y duplicados."""
    hasta = datos["ediciones"][0]["corte"]
    desde = (datetime.strptime(hasta, FECHA) - timedelta(days=dias)).strftime(FECHA)
    notas = [n for tema in datos["temas"].values() for n in tema["notas"]
             if desde <= n["fecha"] < hasta]
    revisadas = [n for n in notas if revision.get(n["id"], {}).get("url") == n["url"]]
    grupos = {nombre: [] for nombre in DIRIGENTES}
    for nota in sorted(revisadas or notas, key=lambda n: n["fecha"], reverse=True):
        if revisadas:
            ficha = revision[nota["id"]]
            if isinstance(ficha.get("titulo"), str) and ficha["titulo"].strip():
                nota = {**nota, "titulo": ficha["titulo"]}
            titulares = set(ficha["titular"])
            nombres = titulares | set(ficha["texto"])
        else:
            titulo = " ".join(palabra(nota["titulo"]).split())
            nombres = titulares = {n for n, patron in PATRONES.items() if patron.search(titulo)}
        for nombre in nombres & grupos.keys():
            grupos[nombre].append({**nota, "en_titulo": nombre in titulares})
    filas = [{"nombre": nombre, "notas": grupo, "medios": len({n["medio"] for n in grupo}),
              "titulares": sum(n["en_titulo"] for n in grupo)} for nombre, grupo in grupos.items()]
    filas.sort(key=lambda f: (-len(f["notas"]), -f["medios"], f["nombre"]))
    return {"filas": filas, "total": len(notas), "revisadas": len(revisadas),
            "dias": dias, "desde": desde, "hasta": hasta}
