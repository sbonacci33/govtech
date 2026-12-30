"""Menciones por nota de Agenda, con la misma regla para los diez dirigentes.

Si un radar revisó el texto de la nota, vale esa revisión. En las demás se buscan nombres en el título.
"""

import json
import re
import unicodedata
from datetime import datetime, timedelta

from hoja import FECHA, en_ventana, palabra, texto

VENTANAS = (3, 7, 15)
DIRIGENTES = ("Martín Llaryora", "Daniel Passerini", "Miguel Siciliano", "Myrian Prunotto", "Rodrigo de Loredo",
              "Gabriel Bornoroni", "Luis Juez", "Natalia de la Sota", "Manuel Calvo", "Juan Pablo Quinteros")
# «Juez» es también un cargo y «De la Sota» nombra a otras personas y lugares. Exigen el nombre completo.
AMBIGUOS = {"Luis Juez", "Natalia de la Sota"}
# Apellidos frecuentes: no cuentan si antes hay otro nombre, como en «Javier Calvo».
FRECUENTES = {"Manuel Calvo", "Juan Pablo Quinteros"}
NO_SON_NOMBRES = set("gobernador intendente ministro diputado legislador concejal presidente a al con contra de del "
                     "el en entre para por pero segun sin sobre tras y".split())
COLUMNAS = {"nota_id", "titulo", "titular", "texto"}


def sin_tildes(valor):
    return unicodedata.normalize("NFKD", valor).encode("ascii", "ignore").decode()


def buscar(dirigente):
    """Arma el buscador de un dirigente en un título: nombre completo o apellido inequívoco."""
    completo = sin_tildes(dirigente)
    exacto = re.compile(rf"\b{completo}\b", re.IGNORECASE)
    apellido = completo.removeprefix("Juan Pablo ").split(maxsplit=1)[-1]
    # Distingue mayúsculas, porque «siciliano» puede ser un gentilicio. «De Loredo» vale con D o con d.
    inicial = f"[{apellido[0].upper()}{apellido[0]}]"
    suelto = re.compile(rf"(?:\b([A-Za-z]+) )?\b{inicial}{apellido[1:]}\b")

    def aparece(titulo):
        titulo = " ".join(sin_tildes(titulo).split())
        if exacto.search(titulo):
            return True
        if dirigente in AMBIGUOS:
            return False
        previas = [hallazgo[1] or "" for hallazgo in suelto.finditer(titulo)]
        return any(dirigente not in FRECUENTES or not p[:1].isupper() or p.casefold() in NO_SON_NOMBRES
                   for p in previas)
    return aparece


BUSCADORES = {nombre: buscar(nombre) for nombre in DIRIGENTES}
# Los radares escriben «Martín Llaryora» o «martin_llaryora».
CLAVES = {palabra(nombre): nombre for nombre in DIRIGENTES}


def nombres(celda):
    claves = (palabra(n.replace("_", " ")) for n in texto(celda).split("|"))
    return sorted({CLAVES[c] for c in claves if c in CLAVES})


def desde_tabla(tabla):
    """Lee la revisión que entrega el puente. Devuelve las notas revisadas y los avisos."""
    if tabla is None:
        return {}, []
    titulos, *filas = tabla or [[]]
    if not COLUMNAS <= set(titulos) or not filas:
        return {}, ["Menciones: el puente no entregó la revisión de los radares. Se usan solo los títulos."]
    revision = {}
    for fila in filas:
        f = dict(zip(titulos, fila))
        revision[texto(f.get("nota_id"))] = {"titulo": texto(f.get("titulo")),
                                             "titular": nombres(f.get("titular")), "texto": nombres(f.get("texto"))}
    return revision, []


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
             if en_ventana(n, desde, hasta)]
    grupos = {nombre: [] for nombre in DIRIGENTES}
    revisadas = 0
    for nota in sorted(notas, key=lambda n: n["fecha"], reverse=True):
        ficha = revision.get(nota["id"])
        # La copia local incluye el enlace, para no asignar la revisión a otra nota.
        if ficha and ficha.get("url", nota["url"]) == nota["url"]:
            revisadas += 1
            if isinstance(ficha.get("titulo"), str) and ficha["titulo"].strip():
                nota = {**nota, "titulo": ficha["titulo"]}
            titulares = set(ficha["titular"])
            nombrados = titulares | set(ficha["texto"])
        else:
            nombrados = titulares = {n for n, aparece in BUSCADORES.items() if aparece(nota["titulo"])}
        for nombre in nombrados & grupos.keys():
            grupos[nombre].append({**nota, "en_titulo": nombre in titulares})
    filas = [{"nombre": nombre, "notas": grupo, "medios": len({n["medio"] for n in grupo}),
              "titulares": sum(n["en_titulo"] for n in grupo)} for nombre, grupo in grupos.items()]
    filas.sort(key=lambda f: (-len(f["notas"]), -f["medios"], f["nombre"]))
    return {"filas": filas, "total": len(notas), "revisadas": revisadas,
            "dias": dias, "desde": desde, "hasta": hasta}
