"""Radar local. Ninguna prueba necesita credenciales, archivos personales ni red."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app
import hoja
from tests.test_agenda import tablas, nota
from tests.test_sitio import LIMPIO


class RadarLocal(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {**LIMPIO, "SINTESIS_PLANILLA": ""}))
        raiz = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(app, "BASE", raiz))
        (raiz / "datos").mkdir()
        self.copia = raiz / "datos/agenda.json"
        (raiz / "datos/ejemplo.json").write_text(json.dumps(tablas()), encoding="utf-8")

    def guardar(self, datos):
        self.copia.write_text(json.dumps(datos), encoding="utf-8-sig")

    def test_sin_configuracion_indica_como_conectar(self):
        pagina = app.create_app(local=True).test_client().get("/")
        self.assertIn("Cómo conectar el radar local", pagina.text)
        self.assertIn("datos/agenda.json", pagina.text)
        self.assertNotIn("Cómo conectar", app.create_app().test_client().get("/").text)

    def test_copia_solo_en_flask_local(self):
        datos = tablas()
        datos["Temas"][1][1] = "Tema de la copia"
        self.guardar(datos)
        cliente = app.create_app(local=True).test_client()
        pagina = cliente.get("/")
        self.assertIn("Copia local", pagina.text)
        self.assertIn("Tema de la copia", pagina.text)
        self.assertNotIn("Cómo conectar", pagina.text)
        self.assertNotIn("/informes/trabajo/", pagina.text)
        self.assertEqual(cliente.get("/informes/trabajo/").status_code, 404)
        self.assertTrue(cliente.get("/datos.json").cache_control.no_store)
        self.assertEqual(cliente.get("/", base_url="http://otro.example.org").status_code, 400)
        self.assertEqual(app.cargar()["temas"]["agua"]["nombre"], "Red de agua")

    def test_archivo_y_puente_explicitos_tienen_prioridad_sobre_copia(self):
        self.guardar({})
        os.environ["SINTESIS_ARCHIVO"] = str(self.copia.with_name("ejemplo.json"))
        self.assertIn("Archivo local", app.create_app(local=True).test_client().get("/").text)
        os.environ["SINTESIS_ENLACE"] = "https://example.org/exec"
        with patch("app.descargar", return_value=tablas()) as descargar:
            html = app.create_app(local=True).test_client().get("/").text
            descargar.assert_called_once()
        self.assertIn("Puente de lectura", html)
        self.assertNotIn("example.org/exec", html)

    def test_no_sustituye_una_fuente_fallida_por_datos_de_ejemplo(self):
        self.guardar({})
        os.environ["SINTESIS_PLANILLA"] = "hoja-de-prueba"
        with patch("app.leer_google", side_effect=RuntimeError("no disponible")), self.assertLogs("app"):
            cliente = app.create_app(local=True).test_client()
            pagina = cliente.get("/")
            self.assertEqual(pagina.status_code, 503)
            self.assertEqual(cliente.get("/datos.json").status_code, 503)
            self.assertNotIn("hoja-de-prueba", pagina.text)
            self.assertNotIn("no disponible", pagina.text)

    def test_renueva_con_aviso_y_recuperacion(self):
        os.environ["SINTESIS_PLANILLA"] = "hoja-de-prueba"
        nueva = tablas()
        nueva["Temas"][1][1] = "Tema actualizado"
        with patch("app.leer_google", side_effect=[tablas(), OSError(), nueva]) as leer, \
                patch("app.monotonic") as reloj:
            cliente = app.create_app(local=True).test_client()
            reloj.return_value = 0
            self.assertIn("Google Sheets", cliente.get("/").text)
            reloj.return_value = 299
            self.assertIn("Resumen semanal", cliente.get("/semana/").text)
            reloj.return_value = 300
            with self.assertLogs("app"):
                pagina = cliente.get("/")
            self.assertIn("Falló la actualización", pagina.text)
            self.assertIn("Red de agua", pagina.text)
            reloj.return_value = 360
            pagina = cliente.get("/")
            self.assertNotIn("Falló la actualización", pagina.text)
            self.assertIn("Tema actualizado", pagina.text)
            self.assertEqual(leer.call_count, 3)

    def test_ranking_y_fuentes_del_periodo(self):
        datos = tablas()
        for i in range(12):
            clave = f"tema-{i:02d}"
            datos["Temas"].append([clave, f"Tema {i:02d}", "Servicios"])
            datos["Notas"].append(nota(clave, "2026-03-14 11:00", clave))
        self.guardar(datos)
        cliente = app.create_app(local=True).test_client()
        dia = cliente.get("/").text
        self.assertEqual(dia.count('href="/agenda/#tema-'), 3)
        self.assertLess(dia.index("<span>Tema 00"), dia.index("<span>Tema 01"))
        agenda = cliente.get("/agenda/").text
        self.assertEqual(agenda.count('<li id="tema-'), 5)
        self.assertIn("Tema 11", agenda)
        self.assertIn("https://example.org/tema-00", agenda)
        self.assertNotIn("https://example.org/v", agenda)
        self.assertIn("https://example.org/v", cliente.get("/semana/").text)


class GoogleSheets(unittest.TestCase):
    @patch("hoja.sesion_google")
    def test_solo_lee_las_cinco_pestanas(self, abrir):
        sesion = abrir.return_value.__enter__.return_value
        datos = tablas()
        sesion.get.return_value.json.return_value = {
            "valueRanges": [{"values": datos[nombre]} for nombre in hoja.COLUMNAS]}
        libro = hoja.leer_google("https://docs.google.com/spreadsheets/d/mi-hoja/edit#gid=1")
        self.assertEqual(libro, datos)
        sesion.get.assert_called_once()
        self.assertEqual(sesion.get.call_args.args[0],
                         "https://sheets.googleapis.com/v4/spreadsheets/mi-hoja/values:batchGet")
        opciones = sesion.get.call_args.kwargs
        self.assertEqual(opciones["params"]["ranges"], [f"'{n}'!A:Z" for n in hoja.COLUMNAS])
        self.assertEqual(opciones["params"]["valueRenderOption"], "UNFORMATTED_VALUE")
        self.assertFalse(opciones["allow_redirects"])

    @patch("hoja.sesion_google")
    def test_no_envia_autorizacion_a_otro_dominio(self, abrir):
        with self.assertRaises(RuntimeError):
            hoja.leer_google("https://example.org/spreadsheets/d/mi-hoja/edit")
        abrir.assert_not_called()

    @patch("hoja.sesion_google")
    def test_fallo_sin_detalles_de_google(self, abrir):
        sesion = abrir.return_value.__enter__.return_value
        sesion.get.side_effect = OSError("información de la cuenta")
        with self.assertRaises(RuntimeError) as error:
            hoja.leer_google("mi-hoja")
        self.assertNotIn("información de la cuenta", str(error.exception))
