"""Lee la planilla y separa las filas útiles de las que hay que corregir.

Una fila con un error queda afuera y deja un aviso. El resto de la edición sigue en pie.
"""

import json
import os
import re
import unicodedata
from datetime import datetime, timedelta
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from territorio import ubicar

FECHA = "%Y-%m-%d %H:%M"
FORMATOS = (FECHA, "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S",
            "%d/%m/%Y %H:%M", "%d/%m/%Y %H:%M:%S")

# Encabezados necesarios. El orden de las columnas puede cambiar y puede haber otras.
# Son opcionales «observacion» en Cortes, y «cargada» y «ubicacion» en Notas.
COLUMNAS = {
    "Medios": "medio_id medio dominio activo sede_o_alcance",
    "Temas": "tema_id tema area",
    "Notas": "nota_id publicada medio_id titulo url tema_id lectura verificada estado",
    "Fichas": "hasta horas tema_id resumen fuentes estado",
    "Cortes": "hasta previstos revisados estado",
}
# El corte de esta hora usa solo la fecha en su dirección. Los demás suman la hora.
CORTE_HABITUAL = "10:00"
ESTADOS = {"muestra": "Edición de muestra", "piloto": "Muestra piloto",
           "cerrado": "Relevamiento completo", "parcial": "Cobertura parcial"}


def descargar(enlace):
    """Pide las seis tablas por HTTPS. No envía la clave a URLs configurables de otros sitios."""
    clave = os.getenv("SINTESIS_CLAVE", "")
    if not re.fullmatch(r"[a-f0-9]{64}", clave):
        raise RuntimeError("Falta configurar la clave privada del puente.")
    if not re.fullmatch(r"https://script[.]google[.]com/macros/s/[A-Za-z0-9_-]+/exec", enlace):
        raise RuntimeError("Revisá la dirección /exec de Apps Script.")
    pedido = Request(enlace, data=json.dumps({"clave": clave}).encode("utf-8"),
                     headers={"User-Agent": "Sintesis", "Content-Type": "application/json"})
    try:
        with urlopen(pedido, timeout=60) as respuesta:
            tablas = json.loads(respuesta.read().decode("utf-8"))
    except (URLError, TimeoutError, OSError, ValueError):
        raise RuntimeError("El puente no respondió con datos válidos. Revisá la implementación.") from None
    if not isinstance(tablas, dict) or "error" in tablas:
        raise RuntimeError("El puente rechazó el pedido o no pudo leer las fuentes.")
    if not all(isinstance(tablas.get(n), list) and tablas[n] for n in (*COLUMNAS, "Menciones")):
        raise RuntimeError("El puente no entregó las seis tablas.")
    if len(tablas["Menciones"]) < 2:
        raise RuntimeError("El puente no entregó revisiones de menciones.")
    return tablas


def sesion_google():
    """Autorización de la computadora. El sitio no guarda claves ni tokens."""
    try:
        import google.auth
        from google.auth.transport.requests import AuthorizedSession
    except ImportError:
        raise RuntimeError("Falta instalar google-auth[requests] en el entorno local.") from None

    permiso = "https://www.googleapis.com/auth/spreadsheets.readonly"
    try:
        credenciales, _ = google.auth.default(scopes=[permiso])
        return AuthorizedSession(credenciales)
    except Exception:
        raise RuntimeError("Revisá la autorización local de Google para leer Sheets.") from None


def leer_google(planilla):
    """Lee las cinco pestañas juntas. Las fechas numéricas conservan la hora de la hoja."""
    referencia = re.fullmatch(r"(?:https://docs\.google\.com/spreadsheets/d/)?"
                              r"([\w-]+)(?:/edit[^\s]*)?", planilla.strip(), re.ASCII)
    if not referencia:
        raise RuntimeError("Revisá el identificador o la URL de SINTESIS_PLANILLA.")
    url = f"https://sheets.googleapis.com/v4/spreadsheets/{referencia[1]}/values:batchGet"
    parametros = {"ranges": [f"'{nombre}'!A:Z" for nombre in COLUMNAS],
                  "majorDimension": "ROWS", "valueRenderOption": "UNFORMATTED_VALUE"}
    with sesion_google() as sesion:
        try:
            respuesta = sesion.get(url, params=parametros, timeout=30, allow_redirects=False)
            respuesta.raise_for_status()
            rangos = respuesta.json()["valueRanges"]
            return {nombre: rango["values"] for nombre, rango in zip(COLUMNAS, rangos, strict=True)}
        except Exception:
            # Las excepciones HTTP pueden traer datos de la cuenta o la URL privada.
            raise RuntimeError("No se pudo leer Google Sheets. Revisá el acceso y las cinco pestañas.") from None


def texto(valor):
    if valor is None:
        return ""
    if isinstance(valor, bool):
        return "si" if valor else "no"
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    return str(valor).strip()


def palabra(valor):
    """Compara estados sin distinguir mayúsculas ni tildes: «Sí», «SI» y VERDADERO valen igual."""
    sin_tildes = unicodedata.normalize("NFKD", texto(valor)).encode("ascii", "ignore").decode()
    limpio = sin_tildes.casefold()
    return "si" if limpio in {"true", "verdadero"} else limpio


def fecha(valor):
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        # Google guarda las fechas de la hoja en días desde el 30/12/1899.
        return (datetime(1899, 12, 30) + timedelta(seconds=round(valor * 86400))).strftime(FECHA)
    for formato in FORMATOS:
        try:
            return datetime.strptime(texto(valor), formato).strftime(FECHA)
        except ValueError:
            continue
    raise ValueError(f"fecha ilegible «{texto(valor)}»")


def dia(valor):
    """El comienzo del día, para las notas que no informan la hora."""
    try:
        return datetime.strptime(texto(valor), "%Y-%m-%d").strftime(FECHA)
    except ValueError:
        return fecha(valor)


def en_ventana(nota, desde, hasta):
    """Una nota sin hora entra cuando su día completo cae dentro de la ventana [desde, hasta)."""
    if nota["sin_hora"]:
        fin = (datetime.strptime(nota["fecha"], FECHA) + timedelta(days=1)).strftime(FECHA)
        return desde <= nota["fecha"] and fin <= hasta
    return desde <= nota["fecha"] < hasta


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
        "el enlace no corresponde al medio",
    )
    # Dos enlaces con distinto rastreo publicitario representan la misma nota.
    parametros = sorted(p for p in url.query.split("&") if p
                        and not p.startswith(("utm_", "gclid=", "fbclid=")))
    return anfitrion.removeprefix("www."), url.path.rstrip("/").removesuffix("/amp"), tuple(parametros)


def limpiar(tablas):
    """Devuelve los datos listos para contar y la lista de avisos para corregir la planilla."""
    avisos = []

    def recorrer(nombre, convertir):
        titulos, *contenido = tablas.get(nombre) or [[]]
        titulos = [texto(t).casefold() for t in titulos]
        faltan = set(COLUMNAS[nombre].split()) - set(titulos)
        exigir(not faltan, f"A la pestaña {nombre} le faltan columnas: {', '.join(sorted(faltan))}.")
        for numero, fila in enumerate(contenido, start=2):
            if not any(texto(celda) for celda in fila):
                continue
            try:
                convertir(dict(zip(titulos, list(fila) + [""] * len(titulos))))
            except ValueError as error:
                avisos.append(f"{nombre}, fila {numero}: {error}.")

    medios, temas, notas, fichas, cortes = {}, {}, {}, [], {}
    enlaces = set()

    def medio(f):
        clave = texto(f["medio_id"])
        exigir(clave and texto(f["medio"]) and texto(f["dominio"]), "faltan datos del medio")
        exigir(clave not in medios, f"medio repetido «{clave}»")
        medios[clave] = {"nombre": texto(f["medio"]), "sede": texto(f["sede_o_alcance"]),
                         "dominio": texto(f["dominio"]).casefold().removeprefix("www."),
                         "activo": palabra(f["activo"]) == "si"}

    def tema(f):
        clave = texto(f["tema_id"])
        # La clave forma parte de la dirección de la página del tema.
        exigir(re.fullmatch(r"[A-Za-z0-9_-]+", clave), f"clave de tema inválida «{clave}»")
        exigir(texto(f["tema"]), f"el tema «{clave}» no tiene nombre")
        exigir(clave not in temas, f"tema repetido «{clave}»")
        temas[clave] = {"id": clave, "nombre": texto(f["tema"]), "area": texto(f["area"])}

    def nota(f):
        verificada = palabra(f["verificada"])
        if (palabra(f["lectura"]), palabra(f["estado"])) != ("completa", "incluida") or (
                verificada not in {"si", "no"}):
            return
        clave, origen = texto(f["nota_id"]), texto(f["medio_id"])
        exigir(clave and texto(f["titulo"]), "falta el identificador o el título")
        exigir(origen in medios, f"medio desconocido «{origen}»")
        exigir(texto(f["tema_id"]) in temas, f"tema desconocido «{texto(f['tema_id'])}»")
        url = comprobar_url(texto(f["url"]), medios[origen]["dominio"])
        exigir(clave not in notas and url not in enlaces, f"nota repetida «{clave}»")
        # Una nota incluida con «no» tiene el día comprobado, pero el medio no informa la hora.
        sin_hora = verificada == "no"
        publicada = dia(f["publicada"]) if sin_hora else fecha(f["publicada"])
        exigir(not sin_hora or publicada.endswith(" 00:00"), "la hora de la nota no está verificada")
        lugar = texto(f.get("ubicacion"))
        entrada = {"id": clave, "fecha": publicada, "fecha_dia": publicada[:10], "sin_hora": sin_hora, "medio": origen,
                   "nombre_medio": medios[origen]["nombre"], "titulo": texto(f["titulo"]),
                   "url": texto(f["url"]), "tema": texto(f["tema_id"]),
                   "cargada": fecha(f["cargada"]) if texto(f.get("cargada")) else "",
                   "lugar": lugar, "zona": ubicar(lugar)}
        enlaces.add(url)
        notas[clave] = entrada

    def ficha(f):
        if palabra(f["estado"]) not in {"revisada", "una fuente"}:
            return
        fuentes = {p.strip() for p in re.split(r"[|,;]", texto(f["fuentes"])) if p.strip()}
        exigir(texto(f["resumen"]) and fuentes, "la ficha no tiene resumen o fuentes")
        fichas.append({"hasta": fecha(f["hasta"]), "tema": texto(f["tema_id"]),
                       "horas": texto(f["horas"]), "texto": texto(f["resumen"]), "fuentes": fuentes})

    def corte(f):
        estado = palabra(f["estado"])
        if estado not in ESTADOS:
            if estado != "abierto":
                raise ValueError(f"estado de corte desconocido «{texto(f['estado'])}»")
            return
        cierre = fecha(f["hasta"])
        jornada, momento = cierre.split()
        clave = jornada if momento == CORTE_HABITUAL else f"{jornada}-{momento.replace(':', '')}"
        exigir(clave not in cortes, f"corte repetido «{cierre}»")
        try:
            previstos, revisados = int(texto(f["previstos"])), int(texto(f["revisados"]))
        except ValueError:
            raise ValueError("la cantidad de medios no es un número") from None
        exigir(0 < revisados <= previstos, "la cantidad de medios revisados no cierra")
        exigir(revisados == previstos or estado != "cerrado", "un corte cerrado tiene medios sin revisar")
        observacion = texto(f.get("observacion"))
        cortes[clave] = {"corte": cierre, "estado": ESTADOS[estado], "previstos": previstos,
                         "revisados": revisados, "observacion": observacion,
                         "reconstruida": palabra(f.get("reconstruida")) == "si"
                         or palabra(observacion).startswith("reconstruccion")}

    for nombre, convertir in (("Medios", medio), ("Temas", tema), ("Notas", nota),
                              ("Fichas", ficha), ("Cortes", corte)):
        recorrer(nombre, convertir)
    return {"medios": medios, "temas": temas, "notas": list(notas.values()),
            "fichas": fichas, "cortes": cortes}, avisos
