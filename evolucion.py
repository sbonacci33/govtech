"""Cómo cambia la cobertura entre una edición y la siguiente.

Solo se comparan ediciones con la misma hora de cierre. Así cada una cuenta 24 horas
distintas y ninguna nota se repite.
"""

EDICIONES = 14
CAMBIO_DE_MUESTRA = '2026-12-29 22:00'


def recorrido(ediciones, edicion):
    """Las últimas ediciones con la misma hora de cierre, de la más vieja a la más nueva."""
    hora = edicion["corte"][11:]
    ampliada = edicion["corte"] >= CAMBIO_DE_MUESTRA
    iguales = [e for e in ediciones if e["corte"][11:] == hora and e["corte"] <= edicion["corte"]
               and (e["corte"] >= CAMBIO_DE_MUESTRA) == ampliada]
    return sorted(iguales, key=lambda e: e["corte"])[-EDICIONES:]


def serie(tramo, contar, maximo=None):
    """Un punto por edición. «alto» es el porcentaje respecto del valor más grande del gráfico."""
    cantidades = [contar(e) for e in tramo]
    tope = maximo or max(cantidades, default=0) or 1
    return [{"dia_id": e["dia_id"], "corte": e["corte"], "reconstruida": e["reconstruida"],
             "cantidad": c, "alto": round(100 * c / tope, 1)} for e, c in zip(tramo, cantidades, strict=True)]


def notas_por_edicion(tramo):
    return serie(tramo, lambda e: e["dia"]["cantidad"])


def notas_del_tema(clave):
    return lambda e: sum(len(t["notas"]) for t in e["dia"]["temas"] if t["id"] == clave)


def notas_del_area(area):
    return lambda e: sum(len(t["notas"]) for t in e["dia"]["temas"] if t["area"] == area)


def comparables(tramo, contadores):
    """Varias series con la misma escala, para que la altura signifique lo mismo en todas."""
    maximo = max((contar(e) for contar in contadores.values() for e in tramo), default=0)
    return {nombre: serie(tramo, contar, maximo) for nombre, contar in contadores.items()}
