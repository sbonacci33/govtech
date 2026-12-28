"""Síntesis. Ejecutá «python app.py» y abrí http://127.0.0.1:5000/"""

import json
import mimetypes
import os
import re
from collections import Counter
from datetime import date
from pathlib import Path
from time import monotonic

from flask import Flask, abort, jsonify, render_template

import evolucion
import territorio
from agenda import preparar, repartir
from hoja import descargar
from lecturas import publicaciones

BASE = Path(__file__).resolve().parent
MESES = ("enero febrero marzo abril mayo junio julio agosto septiembre octubre "
         "noviembre diciembre").split()
DIAS = "lunes martes miércoles jueves viernes sábado domingo".split()
RENOVAR, REINTENTAR = 300, 60  # segundos
# Un punto seguido de mayúscula cierra la oración, salvo después de una abreviatura o una inicial.
FIN_DE_ORACION = re.compile(r"(?<!\bDr)(?<!\bSr)(?<!\bAv)(?<!\bDra)(?<!\bSra)(?<!\bIng)(?<!\bLic)(?<!\bGral)"
                            r"(?<!\s[A-Z])\.\s+(?=[^a-záéíóúñ])")
mimetypes.add_type("application/manifest+json", ".webmanifest")


def configurar():
    """Toma la configuración local de un archivo .env, que Git ignora."""
    archivo = BASE / ".env"
    if archivo.exists():
        for linea in archivo.read_text(encoding="utf-8-sig").splitlines():
            clave, signo, valor = linea.partition("=")
            if signo and not linea.lstrip().startswith("#"):
                os.environ.setdefault(clave.strip(), valor.strip().strip("\"'"))


def con_muestra():
    return not (os.getenv("SINTESIS_ENLACE") or os.getenv("SINTESIS_ARCHIVO"))


def cargar():
    if enlace := os.getenv("SINTESIS_ENLACE"):
        return preparar(descargar(enlace))
    archivo = Path(os.getenv("SINTESIS_ARCHIVO") or BASE / "datos/ejemplo.json")
    return preparar(json.loads(archivo.read_text(encoding="utf-8")))


class Memoria:
    """Guarda la última lectura buena. Si la planilla falla, el sitio la sigue mostrando."""

    def __init__(self, fijos=None):
        self.datos, self.vence = fijos, float("inf") if fijos else 0

    def leer(self, registro):
        if monotonic() >= self.vence:
            try:
                self.datos, espera = cargar(), RENOVAR
            except Exception as error:  # Ninguna falla de los datos debe voltear el sitio.
                registro.warning("No se pudo actualizar la agenda: %s", error)
                espera = REINTENTAR
            self.vence = monotonic() + espera
        return self.datos


def fecha_corta(valor):
    return f"{int(valor[8:10])}\u00a0{MESES[int(valor[5:7]) - 1][:3]}"


def fecha_media(valor):
    return f"{int(valor[8:10])} de {MESES[int(valor[5:7]) - 1]} de {valor[:4]}"


def fecha_larga(valor):
    return f"{DIAS[date.fromisoformat(valor[:10]).weekday()]} {fecha_media(valor)}"


def hora(valor):
    return f"{int(valor[11:13])}:{valor[14:16]}"


def primera_oracion(valor):
    return FIN_DE_ORACION.split(valor, maxsplit=1)[0].rstrip(".") + "."


def sin_cortes(valor):
    """Un espacio fijo evita que «32 °C» o «10 %» queden partidos entre dos renglones."""
    return re.sub(r"(?<=\d) (?=[°%])", "\u00a0", valor)


def plural(cantidad, palabra):
    return f"{cantidad} {palabra}{'' if cantidad == 1 else 's'}"


def notas_de(vista):
    return [n for t in vista["temas"] for n in t["notas"]]


def create_app(datos_fijos=None):
    app = Flask(__name__)
    app.json.ensure_ascii = False
    memoria = Memoria(datos_fijos)
    app.jinja_env.filters.update(fecha_corta=fecha_corta, fecha_media=fecha_media,
                                 fecha_larga=fecha_larga, hora=hora,
                                 primera_oracion=primera_oracion, sin_cortes=sin_cortes)
    app.jinja_env.globals.update(plural=plural)

    def datos():
        return memoria.leer(app.logger)

    @app.context_processor
    def comunes():
        piezas, avisos = publicaciones(con_muestra())
        for aviso in avisos:
            app.logger.warning("Publicación sin mostrar. %s", aviso)
        return {"piezas": piezas, "sitio": os.getenv("SINTESIS_SITIO", "").rstrip("/")}

    @app.after_request
    def cabeceras(respuesta):
        respuesta.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        respuesta.headers["X-Content-Type-Options"] = "nosniff"
        return respuesta

    def en_espera():
        return render_template("error.html", titulo="Estamos actualizando la agenda",
                               mensaje="Volvé a entrar en unos minutos."), 503

    def mostrar(dia, periodo):
        todo = datos()
        if not todo:
            return en_espera()
        edicion = next((e for e in todo["ediciones"] if dia in (None, e["dia_id"])), None)
        if not edicion:
            abort(404)
        vista = edicion[periodo]
        return render_template("edicion.html", edicion=edicion, periodo=periodo, vista=vista,
                               partes=repartir(vista["temas"]),
                               zonas=territorio.comparar(notas_de(vista), vista["temas"]),
                               arcos=evolucion.notas_por_edicion(evolucion.recorrido(todo["ediciones"], edicion)),
                               ultima=edicion is todo["ediciones"][0])

    @app.get("/")
    def inicio():
        return mostrar(None, "dia")

    @app.get("/semana/")
    def semana():
        return mostrar(None, "semana")

    @app.get("/archivo/<dia>/")
    def edicion_dia(dia):
        return mostrar(dia, "dia")

    @app.get("/archivo/<dia>/semana/")
    def edicion_semana(dia):
        return mostrar(dia, "semana")

    @app.get("/archivo/")
    def archivo():
        return render_template("archivo.html", ediciones=(datos() or {}).get("ediciones", []))

    @app.get("/temas/<clave>/")
    def tema(clave):
        encontrado = (datos() or {}).get("temas", {}).get(clave)
        if not encontrado:
            abort(404)
        ediciones = datos()["ediciones"]
        arcos = evolucion.serie(evolucion.recorrido(ediciones, ediciones[0]), evolucion.notas_del_tema(clave))
        return render_template("tema.html", tema=encontrado, arcos=arcos)

    @app.get("/territorio/")
    def pagina_territorio():
        todo = datos()
        if not todo:
            return en_espera()
        edicion = todo["ediciones"][0]
        notas = notas_de(edicion["semana"])
        sedes = sorted({m["sede"] for m in todo["medios"]} - {"Córdoba", "Nacional"})
        return render_template("territorio.html", edicion=edicion, sedes=sedes,
                               zonas=territorio.comparar(notas, edicion["semana"]["temas"]),
                               lugares=territorio.lugares_del_interior(notas)[:10])

    @app.get("/evolucion/")
    def pagina_evolucion():
        todo = datos()
        if not todo:
            return en_espera()
        edicion = todo["ediciones"][0]
        tramo = evolucion.recorrido(todo["ediciones"], edicion)
        temas = edicion["semana"]["temas"][:6]
        areas = Counter()
        for tema in (t for e in tramo for t in e["dia"]["temas"]):
            areas[tema["area"]] += len(tema["notas"])
        return render_template(
            "evolucion.html", edicion=edicion, total=evolucion.notas_por_edicion(tramo),
            claves={t["nombre"]: t["id"] for t in temas},
            temas=evolucion.comparables(tramo, {t["nombre"]: evolucion.notas_del_tema(t["id"]) for t in temas}),
            areas=evolucion.comparables(tramo, {a: evolucion.notas_del_area(a) for a, _ in areas.most_common(8) if a}))

    @app.get("/publicaciones/")
    def indice():
        return render_template("publicaciones.html")

    @app.get("/<any(informes, editoriales):seccion>/<clave>/")
    def pieza(seccion, clave):
        for entrada in publicaciones(con_muestra())[0]:
            if (entrada["seccion"], entrada["id"]) == (seccion, clave):
                return render_template("lectura.html", pieza=entrada)
        abort(404)

    @app.get("/sobre/")
    def sobre():
        return render_template("sobre.html", medios=(datos() or {}).get("medios", []))

    @app.get("/datos.json")
    def datos_json():
        todo = datos()
        if not todo:
            return jsonify(error="La agenda se está actualizando."), 503
        return jsonify(todo["ediciones"][0])

    @app.errorhandler(404)
    def no_encontrado(_):
        return render_template("error.html", titulo="No encontramos esa página",
                               mensaje="Puede que haya cambiado de dirección."), 404

    return app


configurar()

if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000)
