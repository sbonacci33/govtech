"""La conversación en redes: qué piden los comentarios y qué publican los dirigentes.

Lee la hoja LECTURAS del radar digital. Llega por el puente, en la tabla opcional «Redes», o como
una copia por edición en publicaciones/redes. Solo se muestra lo que el radar marcó como publicable.
"""

import json
import re
from datetime import date, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

from hoja import FECHA, exigir, palabra, texto
from lecturas import PUBLICACIONES, enlace_valido

CARPETA = PUBLICACIONES / "redes"
TIPOS = {"demanda": "demandas", "dirigente": "dirigentes", "cruce": "cruces"}
REDES = {"instagram.com": "Instagram", "x.com": "X", "facebook.com": "Facebook", "youtube.com": "YouTube"}
VIGENCIA = timedelta(days=8)  # Hay dos ediciones por semana. Una más vieja no va a la portada.
# La cantidad ya se muestra con puntos y en palabras.
RESPALDO = re.compile(r"\s*Respaldo: [^.]*\.")


def enlace(url):
    partes = urlsplit(url)
    red = REDES.get((partes.hostname or "").removeprefix("www."))
    exigir(enlace_valido(url) and red, "un enlace no es de una red conocida")
    cuenta = partes.path.strip("/").split("/")[0]
    exigir(cuenta, "falta la cuenta en un enlace")
    return {"url": url, "red": red, "cuenta": cuenta}


def numero(valor):
    """Vacío quiere decir que no se midió. Es distinto de cero."""
    limpio = texto(valor)
    exigir(re.fullmatch(r"\d*", limpio), "una cantidad no es un número")
    return int(limpio) if limpio else None


def identificador(fuente):
    """Ignora parámetros de seguimiento y distintas rutas a una misma publicación."""
    url = urlsplit(fuente["url"])
    red = fuente["red"]
    ruta = url.path.strip("/").split("/")
    parametros = parse_qs(url.query)
    if red == "Instagram" and len(ruta) >= 2 and ruta[-2] in ("p", "reel", "tv"):
        return red, ruta[-1]
    if red == "X" and "status" in ruta[:-1]:
        return red, ruta[ruta.index("status") + 1]
    if red == "YouTube":
        if "v" in parametros:
            return red, parametros["v"][0]
        if ruta[0] in ("shorts", "live") and len(ruta) > 1:
            return red, ruta[1]
    if red == "Facebook":
        for clave in ("story_fbid", "fbid", "v"):
            if clave in parametros:
                return red, parametros[clave][0]
        if len(ruta) >= 2 and ruta[-2] in ("posts", "videos", "reel"):
            return red, ruta[-1]
    return None


def limpiar(tabla):
    """Agrupa las filas por edición. Una fila con un error queda afuera y deja un aviso."""
    salida, avisos = {}, []
    titulos, *contenido = tabla or [[]]
    titulos = [texto(t).casefold() for t in titulos]
    for orden, fila in enumerate(contenido, start=2):
        f = dict(zip(titulos, list(fila) + [""] * len(titulos)))
        if palabra(f.get("estado")) != "publicable":
            continue
        try:
            # La planilla puede entregar la fecha de la edición con la hora en cero.
            clave = date.fromisoformat(texto(f["edicion"])[:10]).isoformat()
            desde, hasta = (datetime.strptime(texto(f[c])[:16], FECHA).strftime(FECHA) for c in ("desde", "hasta"))
            exigir(desde <= hasta, "período invertido")
            tipo = palabra(f["tipo"])
            exigir(tipo in TIPOS or tipo == "sintesis", "tipo de lectura desconocido")
            exigir(texto(f["titulo"]) and texto(f["lectura"]), "falta el título o la lectura")
            exigir(tipo != "dirigente" or texto(f["dirigente"]), "falta el nombre del dirigente")
            entrada = {"titulo": texto(f["titulo"]), "dirigente": texto(f["dirigente"]), "orden": numero(f["orden"]) or 0,
                       "texto": RESPALDO.sub("", texto(f["lectura"])).strip(),
                       "publicaciones": numero(f["publicaciones"]), "comentarios": numero(f["comentarios"]),
                       "cuentas": texto(f["medios_o_cuentas"]),
                       "enlaces": [enlace(u.strip()) for u in texto(f["enlaces"]).split("|") if u.strip()]}
            if tipo == "demanda":
                exigir((entrada["comentarios"] or 0) >= 3, "pedido sin tres comentarios medidos")
                exigir((entrada["publicaciones"] or 0) >= 2, "pedido sin dos publicaciones")
                fuentes = {identificador(e) for e in entrada["enlaces"]}
                exigir(len(fuentes - {None}) >= 2, "faltan dos publicaciones distintas verificables")
            if clave in salida:
                existente = salida[clave]
                exigir((desde, hasta) == (existente["desde"], existente["hasta"]), "períodos distintos en la edición")
        except (ValueError, KeyError) as error:
            avisos.append(f"Redes, fila {orden}: {error}.")
            continue
        edicion = salida.setdefault(clave, {"id": clave, "desde": desde, "hasta": hasta, "sintesis": None,
                                            "parcial": palabra(f.get("cobertura")) != "completo",
                                            "demandas": [], "dirigentes": [], "cruces": []})
        if tipo == "sintesis":
            edicion["sintesis"] = entrada
        else:
            edicion[TIPOS[tipo]].append(entrada)
    for clave in [c for c, e in salida.items() if not e["sintesis"]]:
        del salida[clave]
        avisos.append(f"Redes: la edición {clave} no tiene síntesis.")
    for edicion in salida.values():
        for grupo in TIPOS.values():
            edicion[grupo].sort(key=lambda e: e["orden"])
    return salida, avisos


def ediciones(tabla, carpeta=CARPETA):
    """De la más nueva a la más vieja. Si una edición está en los dos lados, vale la del puente."""
    reunidas, avisos = {}, []
    for ruta in sorted(carpeta.glob("*.json")) if carpeta else []:
        try:
            copia, errores = limpiar(json.loads(ruta.read_text(encoding="utf-8-sig")))
        except (ValueError, OSError, TypeError, AttributeError):
            avisos.append(f"Redes: no se pudo leer {ruta.name}.")
            continue
        reunidas.update(copia)
        avisos.extend(errores)
    del_puente, errores = limpiar(tabla)
    reunidas.update(del_puente)
    return sorted(reunidas.values(), key=lambda e: e["id"], reverse=True), avisos + errores


def vigente(lista, corte):
    """Última lectura cerrada en los ocho días previos al corte, inclusive."""
    cierre = datetime.strptime(corte, FECHA)
    desde = (cierre - VIGENCIA).strftime(FECHA)
    return max((e for e in lista if desde <= e["hasta"] <= corte and e["id"] <= corte[:10]),
               key=lambda e: (e["hasta"], e["id"]), default=None)
