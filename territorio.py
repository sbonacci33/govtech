"""Dónde pasa lo que cuentan las notas: la capital, el interior o toda la provincia."""

import re
from collections import Counter, defaultdict

ZONAS = {"capital": "Capital", "interior": "Interior", "varias": "Toda la provincia o varias zonas"}
# Estas expresiones abarcan más de una zona o no permiten saber cuál es.
GENERALES = re.compile(r"\bprovincias?\b|^gran córdoba$|^córdoba$|^(alcance )?nacional$|^argentina$|"
                       r"\bpaís\b|\bjurisdicciones\b|^área metropolitana$")
# Lugares de fuera de la provincia: no cuentan como interior de Córdoba.
AJENOS = set("""buenos aires|caba|ciudad de buenos aires|catamarca|chaco|chubut|corrientes|entre ríos|formosa|jujuy|
la pampa|la rioja|mendoza|misiones|neuquén|río negro|rosario|salta|san juan|san luis|santa cruz|santa fe|
santiago del estero|tierra del fuego|tucumán|bolivia|brasil|chile|paraguay|perú|uruguay|exterior""".replace("\n", "").split("|"))


def partes(lugar):
    """«Río Cuarto y Córdoba capital» nombra dos lugares."""
    return [p.strip() for p in re.split(r",| y | e ", lugar) if p.strip()]


def es_capital(lugar):
    return bool(re.search(r"\bcapital\b", lugar.casefold()))


def es_general(lugar):
    return bool(GENERALES.search(lugar.casefold()))


def es_ajeno(lugar):
    return lugar.casefold() in AJENOS


def ubicar(lugar):
    """Devuelve la zona de una nota según la columna «ubicacion», o vacío si falta el dato."""
    lugares = partes(lugar)
    if not lugares:
        return ""
    if all(es_ajeno(p) for p in lugares):
        return ""
    if any(es_general(p) for p in lugares):
        return "varias"
    capitales = sum(es_capital(p) for p in lugares)
    if capitales == len(lugares):
        return "capital"
    return "varias" if capitales else "interior"


def comparar(notas, temas):
    """Reparte las notas por zona y ordena los temas de cada una."""
    datos = {t["id"]: t for t in temas}
    grupos = defaultdict(Counter)
    for nota in notas:
        if nota["zona"]:
            grupos[nota["zona"]][nota["tema"]] += 1
    total = sum(sum(cuenta.values()) for cuenta in grupos.values())
    if not total:
        return None
    return {"total": total, "sin_dato": len(notas) - total, "zonas": [{
        "id": zona, "nombre": nombre, "cantidad": sum(grupos[zona].values()),
        "porcentaje": round(100 * sum(grupos[zona].values()) / total),
        "temas": [{"id": tema, "nombre": datos[tema]["nombre"], "area": datos[tema]["area"], "cantidad": cantidad}
                  for tema, cantidad in grupos[zona].most_common()],
    } for zona, nombre in ZONAS.items()]}


def lugares_del_interior(notas):
    """Cuenta en cuántas notas aparece cada lugar. Una nota puede nombrar más de uno."""
    return Counter(p for n in notas for p in set(partes(n["lugar"]))
                   if not es_general(p) and not es_capital(p) and not es_ajeno(p) and p.casefold() != "interior").most_common()


VENTANAS = (3, 7, 30)


def ventana(datos, dias):
    """Filtra originales únicos. No suma ediciones de 24 h que se superponen."""
    from datetime import datetime, timedelta
    from hoja import FECHA, en_ventana  # hoja usa ubicar al cargar las notas

    hasta = datos["ediciones"][0]["corte"]
    desde = (datetime.strptime(hasta, FECHA) - timedelta(days=dias)).strftime(FECHA)
    notas = [n for t in datos["temas"].values() for n in t["notas"] if en_ventana(n, desde, hasta)]
    primera = min((n["fecha"] for n in notas), default=None)
    inicio = datos["ediciones"][-1]["dia"]["desde"]
    return {"dias": dias, "desde": desde, "hasta": hasta, "notas": notas,
            "primera": primera, "historial_corto": desde < inicio,
            "medios": len({n["medio"] for n in notas})}
