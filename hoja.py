"""Entrada de solo lectura. El navegador nunca recibe acceso a Google Drive."""

from datetime import datetime, timedelta
from urllib.parse import quote

from agenda import FECHA, exigir

# Encabezados mínimos. El orden de las columnas puede cambiar.
COLUMNAS = {
    "Medios": "medio_id medio dominio activo sede_o_alcance",
    "Temas": "tema_id tema area",
    "Notas": "nota_id publicada medio_id titulo url tema_id lectura verificada estado",
    "Fichas": "hasta horas tema_id resumen fuentes estado",
    "Cortes": "hasta previstos revisados estado",
}


def leer_google(identificador):
    import google.auth
    from google.auth.exceptions import GoogleAuthError
    from google.auth.transport.requests import AuthorizedSession
    from requests.exceptions import RequestException

    url = ("https://sheets.googleapis.com/v4/spreadsheets/"
           + quote(identificador, safe="") + "/values:batchGet")
    parametros = {
        "ranges": [f"'{nombre}'!A:K" for nombre in COLUMNAS],
        "valueRenderOption": "UNFORMATTED_VALUE",
        "dateTimeRenderOption": "SERIAL_NUMBER",
    }
    try:
        credenciales, _ = google.auth.default(
            scopes=["https://www.googleapis.com/auth/spreadsheets.readonly"]
        )
        with AuthorizedSession(credenciales) as sesion:
            respuesta = sesion.get(url, params=parametros, timeout=20)
            respuesta.raise_for_status()
            bloques = respuesta.json()["valueRanges"]
    except (GoogleAuthError, RequestException) as error:
        raise RuntimeError("No se pudo leer la planilla.") from error
    return {nombre: bloque["values"] for nombre, bloque in zip(COLUMNAS, bloques, strict=True)}


def fecha(valor):
    if isinstance(valor, (float, int)):
        # Google guarda las fechas de la hoja en días desde el 30/12/1899.
        instante = datetime(1899, 12, 30) + timedelta(seconds=round(valor * 86400))
    else:
        instante = datetime.strptime(str(valor).strip(), FECHA)
    return instante.strftime(FECHA)


def filas(tablas, nombre):
    titulos, *contenido = tablas[nombre]
    exigir(set(COLUMNAS[nombre].split()) <= set(titulos), f"Revisá las columnas de {nombre}.")
    for fila in contenido:
        if fila and fila[0] != "":
            yield dict(zip(titulos, fila + [""] * len(titulos)))


def cortes_disponibles(tablas):
    return sorted(
        (fecha(c["hasta"]) for c in filas(tablas, "Cortes")
         if c["estado"] in {"piloto", "parcial", "cerrado"}), reverse=True
    )


def adaptar(tablas, cierre):
    cortes = [c for c in filas(tablas, "Cortes") if fecha(c["hasta"]) == cierre]
    exigir(len(cortes) == 1, "Cierre repetido o inexistente.")
    corte = cortes[0]
    medios = {
        m["medio_id"]: {"nombre": m["medio"], "dominio": m["dominio"], "sede": m["sede_o_alcance"]}
        for m in filas(tablas, "Medios") if m["activo"] == "si"
    }
    exigir(len(medios) == int(corte["previstos"]), "El panel no coincide con el cierre.")
    temas = {t["tema_id"]: {"nombre": t["tema"], "area": t["area"]}
             for t in filas(tablas, "Temas")}
    notas = [
        {"id": n["nota_id"], "fecha": fecha(n["publicada"]), "medio": n["medio_id"],
         "titulo": n["titulo"], "url": n["url"], "tema": n["tema_id"]}
        for n in filas(tablas, "Notas")
        if (n["lectura"], n["verificada"], n["estado"]) == ("completa", "si", "incluida")
    ]
    for f in filas(tablas, "Fichas"):
        if f["estado"] not in {"revisada", "una fuente"} or fecha(f["hasta"]) != cierre:
            continue
        periodo = {24: "dia", 168: "semana"}[int(f["horas"])]
        tema = temas[f["tema_id"]]
        exigir(periodo not in tema, "Hay una ficha repetida.")
        tema[periodo] = {"texto": f["resumen"], "fuentes": f["fuentes"].split("|")}
    return {"corte": cierre, "estado": corte["estado"], "revisados": int(corte["revisados"]),
            "medios": medios, "notas": notas, "temas": temas}
