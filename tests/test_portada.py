"""Cobertura de la portada, el archivo y el lector sin red."""

import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import unquote

from app import create_app, edicion_actual
from lecturas import archivo


class Archivo(unittest.TestCase):
    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.raiz = Path(carpeta.name)
        (self.raiz / "informes").mkdir()

    def guardar(self, nombre, fecha, extras=""):
        ruta = self.raiz / "informes" / (nombre + ".toml")
        ruta.write_text(
            f'titulo = "{nombre}"\nfecha = {fecha}\nbajada = "Resumen"\n'
            f'texto = "Primer texto"\n{extras}', encoding="utf-8"
        )

    def test_reciente_primero_y_reemplazo_de_muestras(self):
        self.guardar("muestra", "2026-12-21", "muestra = true")
        self.assertEqual(archivo("informes", self.raiz)[0]["titulo"], "muestra")
        self.guardar("segundo", "2026-12-10")
        self.guardar("anterior", "2026-11-20")
        entradas = archivo("informes", self.raiz)
        self.assertEqual([e["titulo"] for e in entradas], ["segundo", "anterior"])
        self.assertEqual(archivo("editoriales", self.raiz), [])

    def test_fuentes_y_pdf_solo_https(self):
        for campo in ['pdf = "file:///ejemplo.pdf"', '[[fuentes]]\nnombre="X"\nurl="javascript:alert(1)"']:
            self.guardar("prueba", "2026-10-19", campo)
            with self.assertRaises(ValueError):
                archivo("informes", self.raiz)


class Portada(unittest.TestCase):
    def setUp(self):
        entorno = patch.dict(os.environ, {"SINTESIS_HOJA": "", "SINTESIS_ARCHIVO": ""})
        entorno.start()
        self.addCleanup(entorno.stop)
        self.cliente = create_app().test_client()

    def test_limites_y_orden(self):
        datos, cortes = edicion_actual(None)
        for periodo in ("dia", "semana"):
            temas = datos[periodo]["temas"]
            temas += [dict(temas[-1], id=f"tema-{i}") for i in range(14)]
        with patch("app.edicion_actual", return_value=(datos, cortes)):
            html = self.cliente.get("/").text
        tres = re.search(r'<ol class="tres-temas">(.*?)</ol>', html, re.S)[1]
        rankings = re.findall(r'<ol class="ranking">(.*?)</ol>', html, re.S)
        self.assertEqual(tres.count('class="tema"'), 3)
        self.assertEqual([r.count('class="tema"') for r in rankings], [10, 10])
        self.assertLess(html.index('class="destacado"'), html.index('class="tres-temas"'))
        self.assertLess(html.index('class="tres-temas"'), html.index('class="ancho columna"'))

    def test_enlaces_internos(self):
        html = self.cliente.get("/").text
        anclas = re.findall(r' id="([^"]+)"', html)
        self.assertEqual(len(anclas), len(set(anclas)))
        for destino in re.findall(r'href="#([^"]+)"', html):
            self.assertIn(unquote(destino), anclas)

    @patch("app.edicion_actual", side_effect=RuntimeError("sin red"))
    def test_lecturas_disponibles_sin_planilla(self, _):
        respuesta = self.cliente.get("/")
        self.assertEqual(respuesta.status_code, 503)
        self.assertIn("Leer informe", respuesta.text)
        self.assertIn("Leer editorial", respuesta.text)
        self.assertNotIn("Edición de muestra", respuesta.text)
        self.assertNotIn("sin red", respuesta.text)
        self.assertEqual(self.cliente.get("/api/datos").status_code, 503)
