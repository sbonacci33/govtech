"""La página Redes, sus dos fuentes y lo que no se publica. Sin red ni datos privados."""

import json
import os
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import app
import exportar
import menciones
import redes
from agenda import preparar
from tests.test_agenda import tablas
from tests.test_sitio import LIMPIO

TITULOS = ["edicion", "desde", "hasta", "tipo", "orden", "titulo", "dirigente", "lectura", "publicaciones",
           "comentarios", "medios_o_cuentas", "enlaces", "estado", "cobertura"]


def fila(tipo, titulo, edicion="2026-03-14", **otros):
    datos = {"edicion": edicion, "desde": "2026-03-10 02:00", "hasta": f"{edicion} 02:00", "tipo": tipo, "orden": 1,
             "titulo": titulo, "lectura": "Se pide agua. Respaldo: 3 comentarios en 2 publicaciones.", "publicaciones": 2,
             "comentarios": 3, "enlaces": "https://www.instagram.com/municipio/p/a/ | https://x.com/municipio/status/1",
             "estado": "publicable", "cobertura": "parcial", **otros}
    return [datos.get(t, "") for t in TITULOS]


class Redes(TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, LIMPIO))
        self.tabla = [TITULOS, fila("sintesis", "Semana de reclamos"), fila("demanda", "Cortes de agua"),
                      fila("demanda", "Todavía sin respaldo", estado="en_seguimiento"),
                      fila("dirigente", "Recorridas", dirigente="Luis Juez", comentarios=""),
                      fila("dirigente", "Sin publicaciones", dirigente="Manuel Calvo", publicaciones=0, comentarios="", orden=2)]

    def cliente(self, tabla):
        self.datos = preparar({**tablas(), "Redes": tabla})
        return app.create_app(self.datos).test_client()

    def test_pagina_y_portada(self):
        cliente = self.cliente(self.tabla)
        html = cliente.get("/redes/").text
        for esperado in ("Semana de reclamos", "Cortes de agua", "3 comentarios en 2 publicaciones", "Lectura parcial",
                         "https://x.com/municipio/status/1", "Sin publicaciones propias en estos días:</b> Manuel Calvo"):
            self.assertIn(esperado, html)
        self.assertNotIn("Todavía sin respaldo", html)
        self.assertNotIn("Respaldo:", html)
        self.assertEqual(html.count("<h1>"), 1)
        self.assertIn("Cortes de agua", cliente.get("/").text)
        self.assertNotIn("Cortes de agua", cliente.get("/archivo/2026-03-15/").text)
        self.assertEqual(cliente.get("/redes/2026-03-14/").status_code, 200)
        self.assertEqual(cliente.get("/redes/2020-01-01/").status_code, 404)
        self.assertIn("/redes/2026-03-14/", set(exportar.rutas(self.datos, [])))

    def test_sin_lecturas_la_web_sigue_en_pie(self):
        for tabla in (None, [], [TITULOS]):
            cliente = self.cliente(tabla)
            self.assertIn("van a aparecer acá", cliente.get("/redes/").text)
            self.assertNotIn("¿Qué se pide en las redes?", cliente.get("/").text)

    def test_una_edicion_vieja_no_queda_en_la_portada(self):
        cliente = self.cliente([TITULOS, fila("sintesis", "Semana vieja", "2026-03-01")])
        self.assertNotIn("Semana vieja", cliente.get("/").text)
        self.assertIn("Semana vieja", cliente.get("/redes/").text)

    def test_filas_con_errores(self):
        malas = [fila("demanda", "Enlace raro", enlaces="javascript:alert(1)"),
                 fila("demanda", "Otro sitio", enlaces="https://example.org/perfil"),
                 fila("demanda", "Cantidad", comentarios="varios"), fila("otro", "Tipo"), fila("demanda", "Fecha", "ayer"),
                 fila("demanda", "Sin síntesis", "2026-03-11")]
        lista, avisos = redes.ediciones(self.tabla + malas, None)
        self.assertEqual([e["id"] for e in lista], ["2026-03-14"])
        self.assertEqual([d["titulo"] for d in lista[0]["demandas"]], ["Cortes de agua"])
        self.assertEqual(len(avisos), 6)

    def test_vale_el_puente_sobre_la_copia(self):
        with TemporaryDirectory() as raiz:
            (Path(raiz) / "a.json").write_text(json.dumps(
                [TITULOS, fila("sintesis", "Copia"), fila("sintesis", "Anterior", "2026-03-11")]), encoding="utf-8")
            (Path(raiz) / "b.json").write_text("roto", encoding="utf-8")
            lista, avisos = redes.ediciones(self.tabla, Path(raiz))
        self.assertEqual([e["sintesis"]["titulo"] for e in lista], ["Semana de reclamos", "Anterior"])
        self.assertEqual(len(avisos), 1)

    def test_copias_guardadas(self):
        rutas = sorted(redes.CARPETA.glob("*.json"))
        lista, avisos = redes.ediciones(None)
        self.assertEqual(avisos, [])
        self.assertTrue(rutas, "Faltan las copias de publicaciones/redes")
        for ruta in rutas:
            cabecera, *filas = json.loads(ruta.read_text(encoding="utf-8"))
            self.assertEqual({f[cabecera.index("estado")] for f in filas}, {"publicable"}, ruta.name)
        self.assertEqual(sorted(e["id"] for e in lista), [r.stem for r in rutas])
        for edicion in lista:
            datetime.fromisoformat(edicion["hasta"])
            self.assertLessEqual({d["dirigente"] for d in edicion["dirigentes"]}, set(menciones.DIRIGENTES))
            for d in edicion["demandas"]:
                self.assertTrue(d["comentarios"] >= 3 and d["publicaciones"] >= 2, d["titulo"])
