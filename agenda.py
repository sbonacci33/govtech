"""Reglas de conteo. Todas las horas son locales de Córdoba."""

from collections import defaultdict
from datetime import datetime, timedelta

from hoja import FECHA, en_ventana, exigir, limpiar
from menciones import desde_tabla

PERIODOS = {"dia": 24, "semana": 168}
DESTACADOS, LISTADOS = 3, 7


def elegir_resumen(fichas, tema, periodo, corte, notas):
    """Usa un resumen solo si todas sus fuentes están entre las notas que se muestran.

    Prefiere el del mismo corte y período. Si falta, sirve el más reciente que cumpla
    la regla: la semana puede apoyarse en los resúmenes diarios.
    """
    ids = {n["id"] for n in notas}
    validas = [f for f in fichas
               if f["tema"] == tema and f["hasta"] <= corte and f["fuentes"] <= ids]
    if not validas:
        return None
    horas = str(PERIODOS[periodo])
    ficha = max(validas, key=lambda f: (f["hasta"], f["horas"] == horas))
    citados = {n["medio"] for n in notas if n["id"] in ficha["fuentes"]}
    return {"texto": ficha["texto"], "hasta": ficha["hasta"], "una_fuente": len(citados) == 1}


def calcular_periodo(base, corte, periodo, siguiente=None):
    """Toma la ventana [corte - horas, corte) y ordena los temas por cobertura.

    Una edición queda fija con el corte siguiente: las notas cargadas después no la modifican.
    """
    cierre = datetime.strptime(corte, FECHA)
    desde = (cierre - timedelta(hours=PERIODOS[periodo])).strftime(FECHA)
    ayer = (cierre - timedelta(hours=24)).strftime(FECHA)
    notas = sorted((n for n in base["notas"] if en_ventana(n, desde, corte)
                    and not (siguiente and n["cargada"] >= siguiente)),
                   key=lambda n: n["fecha"], reverse=True)
    grupos = defaultdict(list)
    for nota in notas:
        grupos[nota["tema"]].append(nota)

    temas = [{
        **base["temas"][clave], "notas": articulos,
        "medios": len({a["medio"] for a in articulos}),
        "resumen": elegir_resumen(base["fichas"], clave, periodo, corte, articulos),
    } for clave, articulos in grupos.items()]
    # Con igualdad de notas, medios y fecha, el nombre fija un orden reproducible.
    temas.sort(key=lambda t: t["nombre"].casefold())
    temas.sort(key=lambda t: (len(t["notas"]), t["medios"], t["notas"][0]["fecha"]), reverse=True)
    return {"desde": desde, "cantidad": len(notas), "medios": len({n["medio"] for n in notas}),
            "ultimas_24": sum(n["fecha"] >= ayer for n in notas), "temas": temas}


def repartir(temas):
    """Ordena la portada: destacados, ranking y, fuera de él, los temas en varios medios y el resto."""
    corte = DESTACADOS + LISTADOS
    otros = temas[corte:]
    return {"destacados": temas[:DESTACADOS], "ranking": temas[:corte],
            "varios": sorted((t for t in otros if t["medios"] > 1), key=lambda t: t["medios"], reverse=True),
            "resto": [t for t in otros if t["medios"] < 2]}


def preparar(tablas):
    """Arma todas las ediciones publicables, de la más nueva a la más vieja."""
    base, avisos = limpiar(tablas)
    ediciones, siguiente = [], None
    for dia, corte in sorted(base["cortes"].items(), key=lambda c: c[1]["corte"], reverse=True):
        edicion = {"dia_id": dia, **corte,
                   **{p: calcular_periodo(base, corte["corte"], p, siguiente) for p in PERIODOS}}
        siguiente = corte["corte"]
        if edicion["dia"]["cantidad"]:
            ediciones.append(edicion)
        else:
            avisos.append(f"Cortes: el del {dia} no tiene notas en las 24 horas previas.")
    exigir(ediciones, "No hay ningún corte con notas verificadas.")

    ultima = ediciones[0]
    for tema in ultima["dia"]["temas"][:DESTACADOS + LISTADOS]:
        if not tema["resumen"]:
            avisos.append(f"Fichas: falta el resumen de «{tema['id']}» en el corte del {ultima['dia_id']}.")
    revision, faltante = desde_tabla(tablas.get("Menciones"))
    avisos.extend(faltante)
    return {"ediciones": ediciones, "temas": historia(base, ultima),
            "medios": [m for m in base["medios"].values() if m["activo"]],
            "revision": revision, "avisos": avisos}


def historia(base, ultima):
    """Reúne en una sola página todo lo registrado sobre cada tema."""
    paginas = {}
    for clave, tema in base["temas"].items():
        notas = sorted((n for n in base["notas"] if n["tema"] == clave and n["fecha"] < ultima["corte"]),
                       key=lambda n: n["fecha"], reverse=True)
        if notas:
            paginas[clave] = {
                **tema, "notas": notas, "medios": len({n["medio"] for n in notas}),
                "resumen": elegir_resumen(base["fichas"], clave, "dia", ultima["corte"], notas),
            }
    return paginas
