"""Síntesis. Ejecutá «python app.py» y abrí http://127.0.0.1:5000/"""

import json
import mimetypes
import os
import re
from collections import Counter
from datetime import date
from hashlib import sha256
from pathlib import Path
from time import monotonic

from flask import Flask, abort, jsonify, render_template, send_from_directory, url_for
from markupsafe import Markup, escape

import ediciones
import evolucion
import menciones
import redes
import territorio
from agenda import asunto_de, color, color_de_texto, por_asunto, preparar, repartir, trayectorias
from hoja import descargar, leer_google
from lecturas import publicaciones

BASE = Path(__file__).resolve().parent
MESES = ("enero febrero marzo abril mayo junio julio agosto septiembre octubre "
         "noviembre diciembre").split()
DIAS = "lunes martes miércoles jueves viernes sábado domingo".split()
RENOVAR, REINTENTAR = 300, 60  # segundos
# Un punto seguido de mayúscula cierra la oración, salvo después de una abreviatura o una inicial.
FIN_DE_ORACION = re.compile(r"(?<!\bDr)(?<!\bSr)(?<!\bAv)(?<!\bDra)(?<!\bSra)(?<!\bIng)(?<!\bLic)(?<!\bGral)"
                            r"(?<!\s[A-Z])\.\s+(?=[^a-záéíóúñ])")
MARCA = re.compile(r"==(?=\S)(.+?)(?<=\S)==")
RESALTADO_MAXIMO = 170  # Más largo que esto, ya no es una síntesis.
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


def desde_archivo(archivo):
    return preparar(json.loads(archivo.read_text(encoding="utf-8-sig")))


def cargar():
    if enlace := os.getenv("SINTESIS_ENLACE"):
        return preparar(descargar(enlace))
    archivo = Path(os.getenv("SINTESIS_ARCHIVO") or BASE / "datos/ejemplo.json")
    return desde_archivo(archivo)


def fuente_local():
    """Solo al iniciar app.py. La exportación no busca copias ni cuentas locales."""
    if planilla := os.getenv("SINTESIS_PLANILLA"):
        return "Google Sheets", lambda: preparar(leer_google(planilla))
    if os.getenv("SINTESIS_ENLACE"):
        return "Puente de lectura", cargar
    if os.getenv("SINTESIS_ARCHIVO"):
        return "Archivo local", cargar
    copia = BASE / "datos/agenda.json"
    if copia.is_file():
        return "Copia local", lambda: desde_archivo(copia)
    return None, cargar


class Memoria:
    """Guarda la última lectura buena. Si la planilla falla, el sitio la sigue mostrando."""

    def __init__(self, fijos=None, lector=None):
        self.datos, self.vence = fijos, float("inf") if fijos else 0
        self.lector = lector
        self.fallo = False

    def leer(self, registro):
        if monotonic() >= self.vence:
            try:
                self.datos = (self.lector or cargar)()
                self.fallo, espera = False, RENOVAR
            except Exception as error:  # Ninguna falla de los datos debe voltear el sitio.
                motivo = str(error) if isinstance(error, RuntimeError) else type(error).__name__
                registro.warning("No se pudo actualizar la agenda: %s", motivo)
                self.fallo, espera = True, REINTENTAR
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
    return re.sub(r"(?<=\d) (?=[°%])", "\u00a0", sin_marcas(valor))


def sin_marcas(valor):
    return MARCA.sub(r"\1", valor)


def resaltar(valor):
    """Pasa el resaltador. Quien escribe elige con ==dos signos igual==; si no eligió, se marca el comienzo."""
    if MARCA.search(valor):
        # split deja afuera de las marcas las posiciones pares y adentro, las impares.
        partes = MARCA.split(valor)
    else:
        primera = FIN_DE_ORACION.split(valor, maxsplit=1)[0]
        corte = len(primera) + (valor[len(primera):len(primera) + 1] == ".")
        if corte > RESALTADO_MAXIMO:  # De una oración larga queda la primera idea, hasta una coma.
            coma = valor.find(", ", RESALTADO_MAXIMO // 2, corte)
            corte = coma if coma > 0 else corte
        partes = ["", valor[:corte], valor[corte:]]
    return Markup("").join(Markup("<mark>{}</mark>").format(sin_cortes(p)) if i % 2 else escape(sin_cortes(p))
                           for i, p in enumerate(partes))


def colores_de_parrafos(informe, notas, temas):
    """Cada párrafo toma el color del asunto de su frase resaltada o, si no alcanza, del párrafo entero."""
    citadas = informe.get("originales") or notas
    frases = [" ".join(re.findall(r"<mark>(.*?)</mark>", str(resaltar(p)))) for p in informe["parrafos"]]
    return [color_de_texto(f, citadas, temas) or color_de_texto(sin_marcas(p), citadas, temas)
            for f, p in zip(frases, informe["parrafos"])]


def turno(valor):
    return "mañana" if int(valor[11:13]) < 14 else "noche"


def plural(cantidad, palabra):
    return f"{cantidad} {palabra}{'' if cantidad == 1 else 's'}"


def notas_de(vista):
    return [n for t in vista["temas"] for n in t["notas"]]


def estilos():
    """La dirección cambia con el contenido. Así el navegador no mezcla una página nueva con estilos guardados."""
    archivo = Path(__file__).resolve().parent / "static" / "estilos.css"
    return url_for("static", filename=archivo.name, v=sha256(archivo.read_bytes()).hexdigest()[:10])


def create_app(datos_fijos=None, *, local=False):
    app = Flask(__name__)
    app.json.ensure_ascii = False
    origen, lector = fuente_local() if local else (None, None)
    if local:
        app.config["TEMPLATES_AUTO_RELOAD"] = True
        app.config["TRUSTED_HOSTS"] = ["127.0.0.1", "localhost"]
    muestras = origen is None if local else con_muestra()
    memoria = Memoria(datos_fijos, lector)
    app.jinja_env.filters.update(fecha_corta=fecha_corta, fecha_media=fecha_media,
                                 fecha_larga=fecha_larga, hora=hora, turno=turno,
                                 primera_oracion=primera_oracion, sin_cortes=sin_cortes,
                                 sin_marcas=sin_marcas, resaltar=resaltar, color=color, asunto=asunto_de)
    app.jinja_env.globals.update(plural=plural, estilos=estilos)

    def datos():
        return memoria.leer(app.logger)

    if local:
        @app.get("/ilustraciones/<clave>.webp")
        def ilustracion(clave):
            return send_from_directory(BASE / "instance" / "informes", clave + ".webp")

    # Una sola lectura para todas las páginas de una exportación. En local se releen al refrescar.
    catalogo = publicaciones(muestras) if datos_fijos is not None and not local else None

    def biblioteca():
        piezas, avisos = catalogo or publicaciones(muestras)
        if local:
            privadas, errores = publicaciones(False, BASE / "instance")
            for pieza in privadas:
                pieza["tipo"] = pieza.get("tipo_local", pieza["tipo"])
                imagen = BASE / "instance" / "informes" / (pieza["id"] + ".webp")
                pieza["ilustrada"] = pieza["seccion"] == "informes" and imagen.is_file()
            avisos.extend(errores)
            if privadas:
                indices = {(p["seccion"], p["id"]) for p in privadas}
                piezas = privadas + [p for p in piezas if not p.get("muestra")
                                     and (p["seccion"], p["id"]) not in indices]
                piezas.sort(key=lambda p: p["fecha"], reverse=True)
        return piezas, avisos

    @app.context_processor
    def comunes():
        piezas, avisos = biblioteca()
        for aviso in avisos:
            app.logger.warning("Publicación sin mostrar. %s", aviso)
        semanal = next((p for p in piezas if p.get("serie") == "semanal"), None)
        return {"piezas": piezas, "semanal": semanal, "sitio": os.getenv("SINTESIS_SITIO", "").rstrip("/"),
                "origen": origen, "muestra_local": local and muestras, "fallo": memoria.fallo}

    @app.after_request
    def cabeceras(respuesta):
        if local and respuesta.mimetype in {"text/html", "application/json"}:
            respuesta.headers["Cache-Control"] = "no-store"
        respuesta.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        respuesta.headers["X-Content-Type-Options"] = "nosniff"
        return respuesta

    def en_espera():
        if local:
            return render_template("error.html", titulo="No se pudo leer la agenda",
                                   mensaje=f"Revisá la fuente de datos ({origen or 'ejemplo'}) y el README. "
                                           "El próximo intento será en un minuto, al volver a entrar."), 503
        return render_template("error.html", titulo="Estamos actualizando la agenda",
                               mensaje="Volvé a entrar en unos minutos."), 503

    def conversacion(todo):
        """Las lecturas reales no se mezclan con la agenda de muestra."""
        lista, avisos = redes.ediciones((todo or {}).get("redes"), None if muestras else redes.CARPETA)
        for aviso in avisos:
            app.logger.warning("%s", aviso)
        return lista

    def radar_actores(todo, dias=3):
        revision = {}
        if local and not muestras:
            try:
                revision = menciones.leer_revision(BASE / "instance" / "actores.json")
            except (OSError, ValueError):
                app.logger.warning("No se pudo leer la revisión local.")
        # La revisión de los radares es más nueva que la copia local.
        return menciones.calcular(todo, dias, {**revision, **todo["revision"]})

    def mostrar(dia, periodo, *, hoy=False):
        todo = datos()
        if not todo:
            return en_espera()
        edicion = next((e for e in todo["ediciones"] if dia in (None, e["dia_id"])), None)
        if not edicion:
            abort(404)
        if hoy or (dia and periodo == "dia"):
            edicion = {**edicion, "informe": ediciones.resumen_diario(todo, edicion)}
            if edicion["informe"]:
                edicion["informe"] = {**edicion["informe"], "colores": colores_de_parrafos(
                    edicion["informe"], notas_de(edicion["dia"]), todo["temas"])}
        vista = edicion[periodo]
        actores = radar_actores(todo, 1) if hoy else None
        return render_template("hoy.html" if hoy else "edicion.html", edicion=edicion, periodo=periodo, vista=vista,
                               apertura=menciones.apertura(actores, todo["temas"]) if hoy else "",
                               inicio=todo["ediciones"][-1]["dia"]["desde"],
                               primera=min(n["fecha"] for n in notas_de(vista)),
                               cambio=vista["desde"] < evolucion.CAMBIO_DE_MUESTRA <= edicion["corte"],
                               partes=repartir(vista["temas"]), asuntos=por_asunto(vista["temas"]),
                               caminos=trayectorias(edicion),
                               zonas=territorio.comparar(notas_de(vista), vista["temas"]),
                               columnas=evolucion.notas_por_edicion(evolucion.recorrido(todo["ediciones"], edicion)),
                               charla=redes.vigente(conversacion(todo), edicion["corte"]) if hoy else None,
                               actores=actores, ultima=dia is None)

    @app.get("/")
    def inicio():
        return mostrar(None, "dia", hoy=True)

    @app.get("/agenda/")
    def pagina_agenda():
        return mostrar(None, "dia")

    @app.get("/agenda/mes/")
    def pagina_mes():
        return mostrar(None, "mes")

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
        columnas = evolucion.serie(evolucion.recorrido(ediciones, ediciones[0]), evolucion.notas_del_tema(clave))
        return render_template("tema.html", tema=encontrado, columnas=columnas)

    @app.get("/territorio/", defaults={"dias": 7})
    @app.get("/territorio/<int:dias>/")
    def pagina_territorio(dias):
        if dias not in territorio.VENTANAS:
            abort(404)
        todo = datos()
        if not todo:
            return en_espera()
        edicion = todo["ediciones"][0]
        periodo = territorio.ventana(todo, dias)
        notas = periodo["notas"]
        sedes = sorted({m["sede"] for m in todo["medios"]} - {"Córdoba", "Nacional"})
        return render_template("territorio.html", edicion=edicion, sedes=sedes,
                               periodo=periodo, ventanas=territorio.VENTANAS,
                               cambio=periodo["desde"] < evolucion.CAMBIO_DE_MUESTRA <= edicion["corte"],
                               zonas=territorio.comparar(notas, todo["temas"].values()),
                               lugares=territorio.lugares_del_interior(notas)[:10])

    @app.get("/evolucion/")
    def pagina_evolucion():
        todo = datos()
        if not todo:
            return en_espera()
        ultima = todo["ediciones"][0]
        # Tras un cambio de criterio hay una sola edición comparable: mientras tanto se muestra la etapa anterior.
        edicion = next((e for e in todo["ediciones"] if len(evolucion.recorrido(todo["ediciones"], e)) > 1), ultima)
        tramo = evolucion.recorrido(todo["ediciones"], edicion)
        temas = edicion["semana"]["temas"][:6]
        areas = Counter()
        for tema in (t for e in tramo for t in e["dia"]["temas"]):
            areas[tema["area"]] += len(tema["notas"])
        return render_template(
            "evolucion.html", edicion=edicion, anterior=edicion["corte"] < evolucion.CAMBIO_DE_MUESTRA <= ultima["corte"], total=evolucion.notas_por_edicion(tramo),
            claves={t["nombre"]: t["id"] for t in temas},
            colores={**{a: color(a) for a in areas}, **{t["nombre"]: color(t["area"]) for t in temas}},
            temas=evolucion.comparables(tramo, {t["nombre"]: evolucion.notas_del_tema(t["id"]) for t in temas}),
            areas=evolucion.comparables(tramo, {a: evolucion.notas_del_area(a) for a, _ in areas.most_common(8) if a}))

    @app.get("/dirigentes/", defaults={"dias": 3})
    @app.get("/dirigentes/<int:dias>/")
    def pagina_dirigentes(dias):
        if dias not in menciones.VENTANAS:
            abort(404)
        todo = datos()
        if not todo:
            return en_espera()
        actores = radar_actores(todo, dias)
        charla = next(iter(conversacion(todo)), None)
        return render_template("dirigentes.html", actores=actores, apertura=menciones.apertura(actores, todo["temas"]),
                               charla=charla, voces={d["dirigente"]: d for d in charla["dirigentes"]} if charla else {},
                               ventanas=menciones.VENTANAS, edicion=todo["ediciones"][0])

    @app.get("/opd/", defaults={"clave": None})
    @app.get("/opd/<clave>/")
    def pagina_opd(clave):
        lista = conversacion(datos())
        charla = next((e for e in lista if clave in (None, e["id"])), None)
        if clave and not charla:
            abort(404)
        return render_template("opd.html", charla=charla, ediciones=lista, ultima=charla is lista[0] if lista else True)

    # Direcciones de antes del 1 de enero de 2027. Siguen abiertas para no romper enlaces compartidos.
    @app.get("/menciones/", defaults={"dias": 3})
    @app.get("/menciones/<int:dias>/")
    def antes_menciones(dias):
        if dias not in menciones.VENTANAS:
            abort(404)
        return render_template("mudada.html", destino=url_for("pagina_dirigentes", dias=dias), nombre="Dirigentes")

    @app.get("/redes/", defaults={"clave": None})
    @app.get("/redes/<clave>/")
    def antes_redes(clave):
        if clave and clave not in {e["id"] for e in conversacion(datos())}:
            abort(404)
        return render_template("mudada.html", destino=url_for("pagina_opd", clave=clave), nombre="OPD")

    @app.get("/informe-semanal/")
    def informe_semanal():
        todo = datos()
        if not todo:
            return en_espera()
        edicion = todo["ediciones"][0]
        return render_template("informe_semanal.html", edicion=edicion, semana=edicion["semana"])

    @app.get("/publicaciones/")
    def indice():
        todo = datos() or {"ediciones": []}
        diarios = {}
        for edicion in todo["ediciones"]:
            informe = ediciones.resumen_diario(todo, edicion)
            if informe and len(diarios) < 7:
                diarios.setdefault(informe["hasta"], {**informe, "dia_id": edicion["dia_id"]})
        return render_template("publicaciones.html", ediciones=todo["ediciones"], diarios=list(diarios.values()))

    @app.get("/<any(informes, editoriales):seccion>/<clave>/")
    def pieza(seccion, clave):
        for entrada in biblioteca()[0]:
            if (entrada["seccion"], entrada["id"]) == (seccion, clave):
                corte = entrada["corte"] if entrada.get("serie") == "semanal" else None
                archivo = next((e["dia_id"] for e in (datos() or {}).get("ediciones", [])
                                if e["corte"] == corte), None) if corte else None
                return render_template("lectura.html", pieza=entrada, archivo_semanal=archivo,
                                       desde=ediciones.periodo_semanal(corte) if corte else None)
        abort(404)

    @app.get("/metodologia/")
    def metodologia():
        return render_template("metodologia.html", dirigentes=menciones.DIRIGENTES)

    @app.get("/sobre/")
    def sobre():
        return render_template("sobre.html", medios=(datos() or {}).get("medios", []))

    @app.get("/datos.json")
    def datos_json():
        todo = datos()
        if not todo:
            return jsonify(error="La agenda se está actualizando."), 503
        edicion = todo["ediciones"][0]
        # La exportación pública se limita a la fecha, la cobertura y los totales.
        salida = {k: edicion[k] for k in ("corte", "estado", "previstos", "revisados")}
        for periodo in ("dia", "semana"):
            salida[periodo] = {k: edicion[periodo][k] for k in ("cantidad", "medios")}
        return jsonify(salida)

    @app.errorhandler(404)
    def no_encontrado(_):
        return render_template("error.html", titulo="No encontramos esa página",
                               mensaje="Puede que haya cambiado de dirección."), 404

    return app


configurar()

if __name__ == "__main__":
    create_app(local=True).run(host="127.0.0.1", port=5000)
