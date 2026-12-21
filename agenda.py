"""Reglas del monitor. Todas las horas son locales de Córdoba."""

from collections import defaultdict
from datetime import datetime, timedelta
from urllib.parse import urlsplit

FECHA = "%Y-%m-%d %H:%M"
PERIODOS = {"dia": 24, "semana": 168}
ESTADOS = {"muestra": "Edición de muestra", "piloto": "Muestra piloto",
           "cerrado": "Relevamiento completo", "parcial": "Cobertura parcial"}


def exigir(condicion, mensaje):
    if not condicion:
        raise ValueError(mensaje)


def comprobar_url(enlace, dominio):
    url = urlsplit(enlace)
    anfitrion = url.hostname or ""
    exigir(
        url.scheme == "https" and not url.username and not url.password and not url.port
        and (anfitrion == dominio or anfitrion.endswith("." + dominio))
        and url.path.strip("/") and "\\" not in enlace,
        "Revisá el enlace de la nota y el dominio del medio.",
    )
    # Dos enlaces con distinto rastreo publicitario representan la misma nota.
    parametros = sorted(p for p in url.query.split("&") if p
                        and not p.startswith(("utm_", "gclid=", "fbclid=")))
    return anfitrion.removeprefix("www."), url.path.rstrip("/"), tuple(parametros)


def seleccionar_notas(datos, corte):
    """Acepta un archivo histórico y toma la ventana [corte - 168 h, corte)."""
    notas, ids, enlaces = [], set(), set()
    for nota in datos["notas"]:
        fecha = datetime.strptime(nota["fecha"], FECHA)
        if not corte - timedelta(days=7) <= fecha < corte:
            continue
        medio = datos["medios"][nota["medio"]]
        url = comprobar_url(nota["url"], medio["dominio"])
        exigir(nota["tema"] in datos["temas"], "Hay una nota sin tema.")
        exigir(nota["titulo"].strip() and nota["id"], "Nota sin título o identificador.")
        exigir(nota["id"] not in ids and url not in enlaces, "Nota duplicada.")
        ids.add(nota["id"])
        enlaces.add(url)
        notas.append({campo: nota[campo] for campo in
                      ("id", "fecha", "medio", "titulo", "url", "tema")})
    exigir(notas, "El corte no tiene notas verificadas.")
    return sorted(notas, key=lambda n: n["fecha"], reverse=True)


def calcular_periodo(datos, notas, corte, periodo):
    desde = corte - timedelta(hours=PERIODOS[periodo])
    grupos, medios = defaultdict(list), set()
    for nota in notas:
        if nota["fecha"] >= desde.strftime(FECHA):
            grupos[nota["tema"]].append(nota)
            medios.add(nota["medio"])

    temas = []
    for clave, articulos in grupos.items():
        tema = datos["temas"][clave]
        ficha = tema.get(periodo, tema.get("resumen"))
        exigir(ficha and ficha["texto"].strip(), f"Falta el resumen de {clave} en {periodo}.")
        ids = {a["id"] for a in articulos}
        fuentes = set(ficha.get("fuentes", ids))
        exigir(fuentes and fuentes <= ids, f"Fuentes fuera de período o tema en {clave}.")
        medios_citados = {a["medio"] for a in articulos if a["id"] in fuentes}
        temas.append({
            "id": clave, "nombre": tema["nombre"], "area": tema["area"],
            "resumen": ficha["texto"], "fuentes": sorted(fuentes),
            "unaFuente": len(medios_citados) == 1,
            "medios": len({a["medio"] for a in articulos}),
            "notas": [a["id"] for a in articulos],
            "ultima": articulos[0]["fecha"],
        })

    # Con igualdad de cobertura y fecha, el nombre fija un orden reproducible.
    temas.sort(key=lambda t: t["nombre"].casefold())
    temas.sort(key=lambda t: (len(t["notas"]), t["medios"], t["ultima"]), reverse=True)
    return {
        "desde": desde.strftime(FECHA), "medios": len(medios),
        "cantidad": sum(len(t["notas"]) for t in temas), "temas": temas,
    }


def preparar(datos):
    """Construye solo los campos que se pueden mostrar en el navegador."""
    corte = datetime.strptime(datos["corte"], FECHA)
    exigir((corte.hour, corte.minute) == (10, 0), "El cierre debe ser a las 10 h.")
    previstos = len(datos["medios"])
    revisados = datos.get("revisados", previstos)
    exigir(0 < revisados <= previstos, "Revisá la cantidad de medios.")
    exigir(revisados == previstos or datos["estado"] == "parcial", "El corte es parcial.")
    notas = seleccionar_notas(datos, corte)
    panel = {k: {"nombre": v["nombre"], "sede": v["sede"]}
             for k, v in datos["medios"].items()}
    return {
        "corte": datos["corte"], "estado": ESTADOS[datos["estado"]],
        "medio": panel, "revisados": revisados,
        "notas": {a["id"]: a for a in notas},
        **{nombre: calcular_periodo(datos, notas, corte, nombre) for nombre in PERIODOS},
    }
