"""Pruebas de las páginas, las publicaciones y la copia estática. Sin red ni datos privados."""

import io
import os
import posixpath
import re
import tempfile
import unittest
from hashlib import sha256
from contextlib import redirect_stdout
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError

import app
import exportar
from hoja import descargar
from lecturas import publicaciones
from tests.test_agenda import tablas

LIMPIO = {"SINTESIS_ENLACE": "", "SINTESIS_ARCHIVO": "", "SINTESIS_SITIO": ""}


class ConEntorno(unittest.TestCase):
    def setUp(self):
        entorno = patch.dict(os.environ, LIMPIO)
        entorno.start()
        self.addCleanup(entorno.stop)


class Paginas(ConEntorno):
    def test_todas_las_paginas_y_sus_enlaces(self):
        cliente = app.create_app().test_client()
        pendientes, vistas = {"/"}, set()
        while pendientes:
            ruta = pendientes.pop()
            vistas.add(ruta)
            with cliente.get(ruta) as respuesta:
                self.assertEqual(respuesta.status_code, 200, ruta)
                if respuesta.mimetype == "text/html":
                    claves = re.findall(r' id="([^"]+)"', respuesta.text)
                    self.assertEqual(len(claves), len(set(claves)), ruta)
                    pendientes |= set(re.findall(r'(?:href|src)="(/[^"#]*)', respuesta.text)) - vistas
        for esperada in ("/semana/", "/territorio/", "/evolucion/", "/temas/desempleo/", "/informes/trabajo/", "/editoriales/parada/",
                         "/archivo/2026-12-19/", "/metodologia/", "/sobre/", "/publicaciones/"):
            self.assertIn(esperada, vistas)

    def test_los_estilos_cambian_de_direccion_con_su_contenido(self):
        """Sin esto, el navegador puede mostrar una página nueva con los estilos guardados de la anterior."""
        cliente = app.create_app().test_client()
        direccion = re.search(r'href="(/static/estilos\.css\?v=[0-9a-f]{10})"', cliente.get("/").text)[1]
        with cliente.get(direccion) as respuesta:
            self.assertEqual(respuesta.status_code, 200)
            self.assertTrue(direccion.endswith(sha256(respuesta.data).hexdigest()[:10]))

    def test_direcciones_inexistentes(self):
        cliente = app.create_app().test_client()
        for ruta in ("/nada", "/archivo/2020-01-01/", "/temas/nada/", "/informes/nada/", "/borradores/x/"):
            self.assertEqual(cliente.get(ruta).status_code, 404, ruta)

    def test_el_texto_de_la_planilla_no_se_ejecuta(self):
        hoja = tablas()
        hoja["Notas"][1][3] = "<script>externo()</script>"
        os.environ["SINTESIS_ENLACE"] = "https://enlace.reservado/exec"
        with patch("app.descargar", return_value=hoja):
            cliente = app.create_app().test_client()
            html = cliente.get("/").text + cliente.get("/temas/agua/").text
        self.assertNotIn("<script>externo", html)
        self.assertNotIn("enlace.reservado", html)
        self.assertIn("Resumen diario", html)
        self.assertNotIn("Alcance de prueba", html)
        self.assertNotIn("Muestra", html)

    def test_planilla_caida(self):
        os.environ["SINTESIS_ENLACE"] = "https://enlace.reservado/exec"
        with patch("app.descargar", side_effect=RuntimeError("detalle interno")):
            cliente = app.create_app().test_client()
            for ruta in ("/", "/territorio/", "/evolucion/"):
                respuesta = cliente.get(ruta)
                self.assertEqual(respuesta.status_code, 503)
                self.assertNotIn("detalle interno", respuesta.text)
            for ruta in ("/metodologia/", "/sobre/", "/archivo/", "/publicaciones/"):
                self.assertEqual(cliente.get(ruta).status_code, 200)

    @patch.dict(os.environ, {"SINTESIS_CLAVE": "c" * 64})
    def test_el_puente_explica_sus_fallas(self):
        enlace = "https://script.google.com/macros/s/simulacion/exec"
        with patch("hoja.urlopen", side_effect=URLError("x")), self.assertRaisesRegex(RuntimeError, "no respondió"):
            descargar(enlace)
        for cuerpo, mensaje in ((b"<html>Iniciar sesion</html>", "implementación"),
                                (b'{"error": "x"}', "rechazó")):
            with patch("hoja.urlopen", return_value=io.BytesIO(cuerpo)), self.assertRaisesRegex(RuntimeError, mensaje):
                descargar(enlace)


class Publicaciones(unittest.TestCase):
    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.raiz = Path(carpeta.name)
        (self.raiz / "informes").mkdir()

    def guardar(self, nombre, fecha="2026-12-10", extras="", codificacion="utf-8"):
        (self.raiz / "informes" / f"{nombre}.toml").write_text(
            f'titulo = "{nombre}"\nfecha = {fecha}\nbajada = "Resumen"\ntexto = "Primer **texto**"\n{extras}',
            encoding=codificacion)

    def leer(self, muestras=True):
        entradas, self.avisos = publicaciones(muestras, self.raiz)
        return [e["titulo"] for e in entradas]

    def test_orden_y_muestras(self):
        self.guardar("muestra", "2026-12-21", "muestra = true")
        self.assertEqual((self.leer(True), self.leer(False)), (["muestra"], []))
        self.guardar("segundo")
        self.guardar("anterior", "2026-11-20")
        self.assertEqual(self.leer(), ["segundo", "anterior"])

    def test_un_archivo_con_errores_no_afecta_al_resto(self):
        self.guardar("bueno")
        self.guardar("fecha", '"ayer"')
        self.guardar("pdf", extras='pdf = "file:///x.pdf"')
        self.guardar("fuente", extras='[[fuentes]]\nnombre = "X"\nurl = "javascript:alert(1)"')
        (self.raiz / "informes" / "roto.toml").write_text('titulo = "sin cerrar', encoding="utf-8")
        self.assertEqual(self.leer(), ["bueno"])
        self.assertEqual(len(self.avisos), 4)

    def test_bloc_de_notas_fecha_con_comillas_y_nombre_con_tildes(self):
        self.guardar("Elección Córdoba", '"2026-12-10"', codificacion="utf-8-sig")
        entrada = publicaciones(True, self.raiz)[0][0]
        self.assertEqual((entrada["id"], entrada["fecha"]), ("eleccion-cordoba", "2026-12-10"))
        self.assertIn("<strong>texto</strong>", entrada["html"])


class Copia(ConEntorno):
    def exportar(self, sitio=""):
        os.environ["SINTESIS_SITIO"] = sitio
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        destino = Path(carpeta.name) / "dist"
        self.total = exportar.exportar(destino, app.cargar())
        return destino

    def test_los_enlaces_llegan_a_un_archivo(self):
        for sitio in ("", "https://example.org/govtech"):
            destino = self.exportar(sitio)
            for pagina in destino.rglob("*.html"):
                if sitio and pagina.name == "404.html":
                    continue
                for enlace in re.findall(r'(?:href|src)="([^"#]+)', pagina.read_text(encoding="utf-8")):
                    if enlace.startswith("https://"):
                        continue
                    self.assertFalse(enlace.startswith("/"), enlace)
                    archivo = Path(posixpath.normpath((pagina.parent / enlace.split("?")[0]).as_posix()))
                    if sitio and archivo.is_dir():
                        archivo /= "index.html"
                    self.assertTrue(archivo.is_file(), f"{pagina.relative_to(destino)} → {enlace}")

    def test_vista_previa_al_compartir(self):
        html = (self.exportar("https://example.org/govtech") / "informes/trabajo/index.html").read_text(encoding="utf-8")
        self.assertIn('property="og:title" content="El trabajo, entre la cifra y la calle · Síntesis"', html)
        self.assertIn('href="https://example.org/govtech/informes/trabajo/"', html)
        self.assertIn('content="https://example.org/govtech/static/compartir.jpg"', html)

    def test_control_de_atrasos(self):
        datos = app.cargar()
        a_tiempo = datetime(2026, 12, 19, 22, 40, tzinfo=exportar.CORDOBA)
        tarde = datetime(2026, 12, 20, 10, 25, tzinfo=exportar.CORDOBA)
        self.assertEqual(exportar.pendientes(datos, a_tiempo), [])
        self.assertEqual(len(exportar.pendientes(datos, tarde)), 1)

    def test_si_faltan_datos_no_se_publica(self):
        salida = io.StringIO()
        with patch("app.cargar", side_effect=RuntimeError("sin datos")), redirect_stdout(salida):
            self.assertEqual(exportar.principal([]), 1)
        self.assertIn("queda como estaba", salida.getvalue())


if __name__ == "__main__":
    unittest.main()

class BibliotecaLocal(ConEntorno):
    def test_informe_e_imagen_solo_en_local(self):
        with tempfile.TemporaryDirectory() as raiz, patch.object(app, "BASE", Path(raiz)):
            carpeta = Path(raiz) / "instance" / "informes"
            carpeta.mkdir(parents=True)
            (carpeta / "lectura.toml").write_text(
                'titulo="Texto reservado"\nfecha=2026-12-22\nbajada="Resumen"\ntexto="Contenido"')
            (carpeta / "lectura.webp").write_bytes(b"test")
            privado = app.create_app(local=True).test_client()
            publico = app.create_app().test_client()
            self.assertIn("Texto reservado", privado.get("/publicaciones/").text)
            self.assertNotIn("Texto reservado", publico.get("/publicaciones/").text)
            for ruta in ["/informes/lectura/", "/ilustraciones/lectura.webp"]:
                with privado.get(ruta) as respuesta:
                    self.assertEqual(respuesta.status_code, 200)
                self.assertEqual(publico.get(ruta).status_code, 404)
