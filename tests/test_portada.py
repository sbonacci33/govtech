"""La portada pública, el archivo y las dos fuentes del radar de menciones."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app
import menciones
from agenda import preparar
from tests.test_agenda import tablas, nota
from tests.test_sitio import LIMPIO


class Portada(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {**LIMPIO, "SINTESIS_PLANILLA": ""}))
        self.raiz = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(app, "BASE", self.raiz))
        self.datos = preparar(tablas())
        self.local = app.create_app(self.datos, local=True).test_client()
        self.publico = app.create_app(self.datos).test_client()

    def test_informe_semanal_sin_carpeta_privada(self):
        html = self.publico.get("/").text
        self.assertLess(html.index("¿Cuándo se vuelve política"), html.index('<article class="ancho tapa">'))
        self.assertLess(html.index("La semana en los medios"), html.index('id="agenda"'))
        self.assertIn("Datos relevados hasta el 15 de marzo de 2026 a las 10:00 h", html)
        self.assertNotIn("Domingo 15 de marzo de 2026 · 10:00 h", html)
        self.assertIn("/informe-semanal/", self.publico.get("/publicaciones/").text)
        informe = self.publico.get("/informe-semanal/").text
        self.assertIn("Resumen semanal", informe)
        self.assertIn("https://example.org/v", informe)

    def test_publicacion_propia_solo_en_portada_local(self):
        carpeta = self.raiz / "instance" / "informes"
        carpeta.mkdir(parents=True)
        (carpeta / "obra.toml").write_text(
            'titulo="Mi ensayo"\nfecha=2026-03-15\nbajada="Resumen"\ntexto="Texto"', encoding="utf-8")
        (carpeta / "obra.webp").write_bytes(b"imagen")
        html = self.local.get("/").text
        self.assertIn("/ilustraciones/obra.webp", html)
        self.assertLess(html.index("Mi ensayo"), html.index("Agenda actual"))
        self.assertNotIn("Mi ensayo", self.publico.get("/").text)
        archivo = self.local.get("/archivo/2026-03-15/").text
        self.assertNotIn("Mi ensayo", archivo)
        self.assertIn("Archivo de la agenda", archivo)
        self.assertNotIn("Menciones políticas", archivo)

    def test_revision_privada_exige_id_y_url_y_no_mezcla_metodos(self):
        carpeta = self.raiz / "instance"
        carpeta.mkdir()
        archivo = carpeta / "actores.json"
        archivo.write_text(json.dumps({
            "a": {"url": "https://example.org/a", "titulo": "Título original",
                  "titular": ["Luis Juez"], "texto": ["Luis Juez"]},
            "v": {"url": "https://example.org/otra", "titular": [], "texto": ["Luis Juez"]},
        }))
        (self.raiz / "datos").mkdir()
        (self.raiz / "datos" / "agenda.json").write_text(json.dumps(tablas()))
        cliente = app.create_app(local=True).test_client()
        html = cliente.get("/menciones/").text
        self.assertIn("1 de las 2 notas", html)
        self.assertIn("Título original", html)
        self.assertIn("https://example.org/a", html)
        self.assertNotIn("https://example.org/v", html)
        self.assertIn("Coincidencias en", self.publico.get("/menciones/").text)
        archivo.write_text("roto")
        with self.assertLogs("app"):
            self.assertIn("Solo títulos registrados", cliente.get("/").text)

    def test_periodos_y_homonimos(self):
        hoja = tablas()
        for clave, fecha, titulo in (
            ("a1", "2026-03-12 10:00", "Luis Juez y Luis Juez"),
            ("a2", "2026-03-12 09:59", "Luis Juez"),
            ("a3", "2026-03-04 10:00", "Luis Juez"),
            ("a4", "2026-03-15 10:00", "Luis Juez"),
            ("a5", "2026-03-15 09:00", "El juez y José Manuel de la Sota"),
        ):
            fila = nota(clave, fecha)
            fila[3] = titulo
            hoja["Notas"].append(fila)
        datos = preparar(hoja)
        for dias, cantidad in ((3, 1), (7, 2), (15, 3)):
            filas = menciones.calcular(datos, dias, {})["filas"]
            self.assertEqual(filas[0]["nombre"], "Luis Juez")
            self.assertEqual(sum(len(f["notas"]) for f in filas), cantidad)
        self.assertEqual(self.publico.get("/menciones/30/").status_code, 404)
