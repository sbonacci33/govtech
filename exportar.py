"""Convierte el sitio en una carpeta de páginas HTML.

  python exportar.py              genera dist/ (se abre con doble clic en dist/index.html)
  python exportar.py --controlar  revisa si hay algo para corregir y termina con error si lo hay
"""

import os
import posixpath
import re
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import app as sitio
import menciones
import redes
from hoja import FECHA
from lecturas import publicaciones

DESTINO = Path("dist")
CORDOBA = timezone(timedelta(hours=-3))
DEMORA_MAXIMA = timedelta(hours=14)  # Hay un cierre cada 12 horas.


def rutas(datos, piezas):
    yield from ("/", "/semana/", "/territorio/", "/evolucion/", "/archivo/", "/metodologia/", "/sobre/", "/datos.json")
    yield from ("/publicaciones/", "/opd/", "/informe-semanal/", "/dirigentes/", "/dirigentes/7/", "/dirigentes/15/")
    yield from ("/agenda/", "/agenda/mes/", "/territorio/3/", "/territorio/30/", "/dirigentes/1/")
    # Direcciones anteriores, que llevan a las nuevas.
    yield from ("/redes/", "/menciones/", "/menciones/1/", "/menciones/7/", "/menciones/15/")
    for edicion in datos["ediciones"]:
        yield f"/archivo/{edicion['dia_id']}/"
        yield f"/archivo/{edicion['dia_id']}/semana/"
    for clave in datos["temas"]:
        yield f"/temas/{clave}/"
    for charla in redes.ediciones(datos.get("redes"), None if sitio.con_muestra() else redes.CARPETA)[0]:
        yield f"/opd/{charla['id']}/"
        if charla["id"] == "2026-12-31":  # La única que se publicó con la dirección anterior.
            yield "/redes/2026-12-31/"
    for pieza in piezas:
        yield f"/{pieza['seccion']}/{pieza['id']}/"


def relativizar(html, ruta, con_servidor):
    """Las direcciones relativas funcionan en una subcarpeta y también al abrir la carpeta sin conexión."""
    def cambiar(hallazgo):
        atributo, destino, ancla = hallazgo.groups()
        es_pagina = not posixpath.splitext(destino)[1]
        if es_pagina and not con_servidor:
            destino, es_pagina = posixpath.join(destino, "index.html"), False
        relativa = posixpath.relpath(destino, ruta) + ("/" if es_pagina else "")
        return f'{atributo}="{relativa}{ancla or ""}"'
    return re.sub(r'\b(href|src)="(/[^"#]*)(#[^"]*)?"', cambiar, html)


def exportar(destino, datos):
    if destino.exists():
        shutil.rmtree(destino)
    shutil.copytree(sitio.BASE / "static", destino / "static")
    piezas, _ = publicaciones(sitio.con_muestra())
    raiz = os.getenv("SINTESIS_SITIO", "").rstrip("/")
    cliente = sitio.create_app(datos).test_client()
    total = 0
    for ruta in rutas(datos, piezas):
        respuesta = cliente.get(ruta)
        if respuesta.status_code != 200:
            raise RuntimeError(f"La página {ruta} respondió {respuesta.status_code}.")
        archivo = destino / ruta.strip("/")
        if not archivo.suffix:
            archivo /= "index.html"
        archivo.parent.mkdir(parents=True, exist_ok=True)
        contenido = respuesta.text
        archivo.write_text(contenido if archivo.suffix == ".json" else relativizar(contenido, ruta, bool(raiz)),
                           encoding="utf-8")
        total += 1

    # La página de error puede aparecer en cualquier dirección, así que usa enlaces completos.
    error = cliente.get("/404").text
    (destino / "404.html").write_text(
        re.sub(r'\b(href|src)="/', rf'\1="{raiz}/', error) if raiz else relativizar(error, "/", False),
        encoding="utf-8")
    return total


def pendientes(datos, ahora=None):
    """Lo que Santiago tiene que revisar: publicaciones con errores y datos atrasados."""
    lista = [f"Publicación sin mostrar. {a}" for a in publicaciones(sitio.con_muestra())[1]]
    corte = datetime.strptime(datos["ediciones"][0]["corte"], FECHA).replace(tzinfo=CORDOBA)
    if (ahora or datetime.now(CORDOBA)) - corte > DEMORA_MAXIMA:
        lista.append(f"La última edición es del {datos['ediciones'][0]['dia_id']}. Revisá el relevamiento diario.")
    return lista


def avisar(tipo, mensajes):
    # Con este formato GitHub destaca los avisos en el resumen de la tarea.
    prefijo = f"::{tipo}::" if os.getenv("GITHUB_ACTIONS") else "- "
    for mensaje in mensajes:
        print(prefijo + mensaje)


def ultimo_turno(ahora):
    """Hora del último cierre previsto en Córdoba, también al reintentar de madrugada."""
    hora = 10 if 10 <= ahora.hour < 22 else 22
    cierre = ahora.replace(hour=hora, minute=0, second=0, microsecond=0)
    return cierre if cierre <= ahora else cierre - timedelta(days=1)


def preparar_publicacion():
    """Comprueba la misma lectura que se exporta. Los registros de Actions son públicos."""
    if not os.getenv("SINTESIS_ENLACE") or not os.getenv("SINTESIS_CLAVE"):
        avisar("error", ["Falta configurar la conexión en Actions."])
        return 1
    try:
        datos = sitio.cargar()
        edicion = datos["ediciones"][0]
        momento = datetime.strptime(edicion["corte"], FECHA).replace(tzinfo=CORDOBA)
        revision = menciones.calcular(datos, 7, datos["revision"])
        ahora = datetime.now(CORDOBA)
        if momento > ahora or pendientes(datos, ahora):
            avisar("error", ["Revisá el cierre, su antigüedad (14 h) y los informes antes de publicar."])
            return 1
        if not revision["revisadas"]:
            avisar("error", ["Sin revisiones de menciones asociadas a las notas de la semana."])
            return 1
        if any(a.startswith("Cortes") for a in datos["avisos"]):
            avisar("error", ["Hay cierres inválidos o sin notas. Revisá Cortes."])
            return 1
        if os.getenv("GITHUB_EVENT_NAME") == "schedule" and momento < ultimo_turno(ahora):
            avisar("warning", ["Todavía falta el cierre del turno. Se conserva la edición publicada."])
            return 0
        total = exportar(DESTINO, datos)
        if datos["avisos"]:
            avisar("warning", [f'{len(datos["avisos"])} avisos de datos. Revisá la fuente en privado.'])
        print("Conexión y controles correctos. Se generó el sitio." if total else "Sin páginas.")
        return 0
    except Exception:
        avisar("error", ["No se generó la edición. Verificá el puente, sus permisos y las seis tablas."])
        return 1


def principal(argumentos):
    if "--preparar" in argumentos:
        return preparar_publicacion()
    try:
        datos = sitio.cargar()
    except Exception as error:
        avisar("error", [f"El sitio publicado queda como estaba. {error}"])
        return 1
    if "--controlar" in argumentos:
        lista = pendientes(datos)
        avisar("error", lista)
        return 1 if lista else 0
    total = exportar(DESTINO, datos)
    avisar("warning", datos["avisos"])
    print(f"{total} páginas en {DESTINO}/. Última edición: {datos['ediciones'][0]['dia_id']}.")
    return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
