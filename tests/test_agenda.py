"""Pruebas locales. No se hacen solicitudes de red ni se usan datos privados."""

import json
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from agenda import preparar
from app import BASE, create_app, hoja_en_cache
from exportar import exportar
from hoja import adaptar, cortes_disponibles, fecha


def ejemplo():
    return json.loads((BASE / "datos/ejemplo.json").read_text(encoding="utf-8"))


def tablas():
    corte = "2026-03-15 10:00"
    return {
        "Cortes": [
            ["hasta", "previstos", "revisados", "estado"],
            [corte, 1, 1, "cerrado"],
            ["2026-03-16 10:00", 1, 0, "abierto"],
        ],
        "Medios": [
            ["medio_id", "medio", "dominio", "activo", "sede_o_alcance"],
            ["local", "Local", "example.org", "si", "Interior"],
        ],
        "Temas": [["tema_id", "tema", "area"], ["agua", "Red de agua", "Servicios"]],
        "Notas": [
            ["nota_id", "publicada", "medio_id", "titulo", "url",
             "tema_id", "lectura", "verificada", "estado"],
            ["a", "2026-03-14 10:00", "local", "Obras", "https://example.org/1",
             "agua", "completa", "si", "incluida"],
        ],
        "Fichas": [
            ["hasta", "horas", "tema_id", "resumen", "fuentes", "estado"],
            [corte, 24, "agua", "Resumen diario", "a", "una fuente"],
            [corte, 168, "agua", "Resumen semanal", "a", "una fuente"],
        ],
    }


class Conteo(unittest.TestCase):
    def test_muestra(self):
        datos = preparar(ejemplo())
        self.assertEqual(datos["dia"]["cantidad"], 8)
        self.assertEqual(datos["semana"]["cantidad"], 13)
        self.assertEqual(datos["dia"]["temas"][0]["id"], "desempleo")
        self.assertEqual(datos["semana"]["temas"][0]["medios"], 2)

    def test_limites_y_estado(self):
        hoja = tablas()
        for indice, (hora, verificada) in enumerate([
            ("2026-03-08 10:00", "si"), ("2026-03-15 10:00", "si"),
            ("2026-03-15 08:00", "no"), ("2026-03-08 09:59", "si"),
        ]):
            hoja["Notas"].append([str(indice), hora, "local", "Obras",
                                  f"https://example.org/b{indice}", "agua",
                                  "completa", verificada, "incluida"])
        self.assertEqual(cortes_disponibles(hoja), ["2026-03-15 10:00"])
        datos = preparar(adaptar(hoja, "2026-03-15 10:00"))
        self.assertEqual(datos["dia"]["cantidad"], 1)
        self.assertEqual(datos["semana"]["cantidad"], 2)
        self.assertTrue(datos["semana"]["temas"][0]["unaFuente"])

    def test_fecha_nativa_de_sheets(self):
        instante = datetime(2026, 3, 15, 10)
        numero = (instante - datetime(1899, 12, 30)).total_seconds() / 86400
        self.assertEqual(fecha(numero), "2026-03-15 10:00")

    def test_duplicados_dominio_y_fuente(self):
        datos = ejemplo()
        nota = datos["notas"][0]
        for url in ["https://example.org/noticia", nota["url"] + "?utm_source=correo"]:
            datos["notas"].append(dict(nota, id="otra", url=url))
            with self.assertRaises(ValueError):
                preparar(datos)
            datos["notas"].pop()
        datos["temas"]["desempleo"]["dia"] = {"texto": "Texto", "fuentes": ["ajena"]}
        with self.assertRaises(ValueError):
            preparar(datos)


class Web(unittest.TestCase):
    def setUp(self):
        entorno = patch.dict(os.environ, {"SINTESIS_HOJA": "", "SINTESIS_ARCHIVO": ""})
        entorno.start()
        self.addCleanup(entorno.stop)
        self.addCleanup(hoja_en_cache.cache_clear)
        app = create_app()
        app.testing = True
        self.cliente = app.test_client()

    def test_paginas(self):
        for ruta in ["/", "/radar", "/static/estilos.css", "/static/agenda.js", "/static/conversacion.webp"]:
            with self.cliente.get(ruta) as respuesta:
                self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(self.cliente.get("/?corte=inexistente").status_code, 404)
        self.assertEqual(self.cliente.get("/api/datos").json["dia"]["cantidad"], 8)
        self.assertEqual(self.cliente.post("/api/datos").status_code, 405)

    @patch("app.leer_google")
    def test_hoja_privada_y_cache(self, leer):
        os.environ["SINTESIS_HOJA"] = "identificador-reservado"
        origen = tablas()
        origen["Notas"][1][3] = "<script>externo()</script>"
        leer.return_value = origen
        doc = self.cliente.get("/").text
        self.assertNotIn("identificador-reservado", doc)
        self.assertNotIn("<script>externo()", doc)
        self.assertIn("Resumen semanal", doc)
        self.assertIn("Resumen diario", doc)
        self.assertEqual(self.cliente.get("/api/datos").json["estado"], "Relevamiento completo")
        leer.assert_called_once()

    @patch("app.leer_google", side_effect=RuntimeError("interno"))
    def test_no_sustituye_fallos_con_la_muestra(self, leer):
        os.environ["SINTESIS_HOJA"] = "prueba"
        respuesta = self.cliente.get("/")
        self.assertEqual(respuesta.status_code, 503)
        self.assertNotIn("Edición de muestra", respuesta.text)
        self.assertNotIn("interno", respuesta.text)

    def test_html_sin_servidor(self):
        with tempfile.TemporaryDirectory() as carpeta:
            destino = Path(carpeta) / "informe.html"
            exportar(destino)
            html = destino.read_text(encoding="utf-8")
            self.assertNotIn("/static/", html)
            self.assertIn("data:image/svg+xml", html)
            self.assertIn("window.print()", html)
