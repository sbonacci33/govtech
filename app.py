"""Síntesis. Para editar el diseño, empezá por templates/index.html."""

import json
import os
from functools import lru_cache
from pathlib import Path
from time import monotonic

from flask import Flask, abort, jsonify, render_template, request

from agenda import preparar
from hoja import adaptar, cortes_disponibles, leer_google
from lecturas import publicaciones

BASE = Path(__file__).resolve().parent


@lru_cache(maxsize=1)
def hoja_en_cache(identificador, intervalo):
    # Un pedido a Sheets por cada cinco minutos de actividad en cada proceso.
    return leer_google(identificador)


def edicion_actual(fecha):
    hoja = os.getenv("SINTESIS_HOJA")
    archivo = os.getenv("SINTESIS_ARCHIVO")
    if hoja or archivo:
        tablas = (hoja_en_cache(hoja, int(monotonic() // 300)) if hoja
                  else json.loads(Path(archivo).read_text(encoding="utf-8")))
        disponibles = cortes_disponibles(tablas)
        if not disponibles:
            raise ValueError("No hay cortes cerrados.")
        if fecha and fecha not in disponibles:
            abort(404)
        return preparar(adaptar(tablas, fecha or disponibles[0])), disponibles

    ejemplo = json.loads((BASE / "datos/ejemplo.json").read_text(encoding="utf-8"))
    if fecha and fecha != ejemplo["corte"]:
        abort(404)
    return preparar(ejemplo), [ejemplo["corte"]]


def create_app():
    app = Flask(__name__)

    @app.after_request
    def cabeceras(respuesta):
        if request.endpoint != "static":
            respuesta.headers["Cache-Control"] = "private, no-store"
        respuesta.headers["Referrer-Policy"] = "no-referrer"
        respuesta.headers["X-Content-Type-Options"] = "nosniff"
        return respuesta

    @app.get("/")
    @app.get("/radar")
    @app.get("/api/datos")
    def agenda():
        try:
            datos, cortes = edicion_actual(request.args.get("corte"))
        except (KeyError, IndexError, ValueError, TypeError, OSError, RuntimeError) as error:
            app.logger.warning("No se pudo preparar la agenda (%s)", type(error).__name__)
            if request.path == "/api/datos":
                return fallo(503)
            # Un error de la planilla no debe ocultar los informes y editoriales.
            return render_template(
                "index.html", datos=None, cortes=[], **publicaciones()
            ), 503
        if request.path == "/api/datos":
            return jsonify(datos)
        return render_template("index.html", datos=datos, cortes=cortes, **publicaciones())

    def fallo(estado):
        texto = ("El corte solicitado no está disponible." if estado == 404
                 else "No pudimos consultar la agenda. Probá de nuevo en unos minutos.")
        if request.path == "/api/datos":
            return jsonify(error=texto), estado
        return render_template("error.html", mensaje=texto), estado

    @app.errorhandler(404)
    def no_encontrado(_):
        return fallo(404)

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000)
