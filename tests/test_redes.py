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

    def test_pedidos_con_respaldo_insuficiente(self):
        repetido = "https://www.instagram.com/p/ABC/ | https://instagram.com/municipio/p/ABC/?utm_source=x"
        for cambios in ({"comentarios": 2}, {"comentarios": ""}, {"publicaciones": 1},
                        {"publicaciones": ""}, {"enlaces": repetido}, {"enlaces": ""}):
            with self.subTest(cambios=cambios):
                lista, avisos = redes.ediciones(self.tabla + [fila("demanda", "Descartado", **cambios)], None)
                self.assertEqual([d["titulo"] for d in lista[0]["demandas"]], ["Cortes de agua"])
                self.assertEqual(len(avisos), 1)

    def test_sin_medicion_y_cero_son_distintos(self):
        for cantidad, esperado in (("", "Comentarios sin medir · Publicaciones sin medir"),
                                   (0, "0 comentarios en 0 publicaciones")):
            tabla = [TITULOS, fila("sintesis", "Lectura", comentarios=cantidad, publicaciones=cantidad)]
            html = self.cliente(tabla).get("/opd/").text
            self.assertIn(esperado, html)

    def test_la_escala_usa_el_maximo_aunque_no_sea_el_primero(self):
        html = self.cliente(self.tabla + [fila("demanda", "Transporte", comentarios=12, orden=2)]).get("/").text
        self.assertIn('--p:25.0%"><span>Cortes de agua', html)
        self.assertIn('--p:100.0%"><span>Transporte', html)

    def test_una_edicion_futura_no_oculta_la_vigente(self):
        tabla = self.tabla + [fila("sintesis", "Futura", "2026-03-16"),
                              fila("demanda", "Pedido futuro", "2026-03-16")]
        cliente = self.cliente(tabla)
        self.assertIn("Cortes de agua", cliente.get("/").text)
        self.assertNotIn("Pedido futuro", cliente.get("/").text)
        self.assertIn("Cortes de agua", cliente.get("/opd/").text)
        self.assertIn("Recorridas", cliente.get("/dirigentes/").text)

    def test_limites_de_vigencia_y_archivo(self):
        lista, _ = redes.ediciones(self.tabla, None)
        self.assertIsNone(redes.vigente(lista, "2026-03-14 01:59"))
        self.assertIs(redes.vigente(lista, "2026-03-14 02:00"), lista[0])
        self.assertIs(redes.vigente(lista, "2026-03-22 02:00"), lista[0])
        self.assertIsNone(redes.vigente(lista, "2026-03-22 02:01"))
        vieja = [TITULOS, fila("sintesis", "Anterior", "2026-03-05", desde="2026-03-01 02:00"),
                 fila("dirigente", "Actividad vieja", "2026-03-05", desde="2026-03-01 02:00", dirigente="Luis Juez", lectura="Actividad vieja")]
        cliente = self.cliente(vieja)
        self.assertNotIn("Actividad vieja", cliente.get("/dirigentes/").text)
        self.assertIn("Actividad vieja", cliente.get("/opd/2026-03-05/").text)

    def test_pagina_y_portada(self):
        cliente = self.cliente(self.tabla)
        html = cliente.get("/opd/").text
        for esperado in ("Semana de reclamos", "Cortes de agua", "3 comentarios en 2 publicaciones", "Lectura parcial",
                         "https://x.com/municipio/status/1", "no una encuesta"):
            self.assertIn(esperado, html)
        self.assertNotIn("Todavía sin respaldo", html)
        self.assertNotIn("Respaldo:", html)
        self.assertEqual(html.count("<h1"), 1)
        self.assertIn("Cortes de agua", cliente.get("/").text)
        self.assertNotIn("Cortes de agua", cliente.get("/archivo/2026-03-15/").text)
        self.assertEqual(cliente.get("/opd/2026-03-14/").status_code, 200)
        self.assertEqual(cliente.get("/opd/2020-01-01/").status_code, 404)
        self.assertIn("/opd/2026-03-14/", set(exportar.rutas(self.datos, [])))

    def test_los_diez_dirigentes_con_medios_y_redes(self):
        html = self.cliente(self.tabla).get("/dirigentes/").text
        fichas = dict(zip(menciones.DIRIGENTES, [""] * 10))
        for bloque in html.split('<article class="dirigente"')[1:]:
            fichas[bloque.split("<h3>")[1].split("</h3>")[0]] = bloque
        self.assertEqual(set(fichas), set(menciones.DIRIGENTES))
        self.assertIn("Recorridas", fichas["Luis Juez"])
        self.assertIn("Sin publicaciones propias", fichas["Manuel Calvo"])
        # Que falte la lectura no es lo mismo que no haber publicado.
        self.assertIn("Sin lectura disponible", fichas["Martín Llaryora"])
        self.assertIn("Sin lectura disponible", self.cliente(None).get("/dirigentes/").text)

    def test_direcciones_anteriores(self):
        cliente = self.cliente(self.tabla)
        for antes, ahora in (("/redes/", "/opd/"), ("/redes/2026-03-14/", "/opd/2026-03-14/"),
                             ("/menciones/", "/dirigentes/"), ("/menciones/7/", "/dirigentes/7/")):
            self.assertIn(f'id="destino" href="{ahora}"', cliente.get(antes).text)
        self.assertEqual(cliente.get("/redes/2020-01-01/").status_code, 404)

    def test_resaltador(self):
        for texto, esperado in (
            ("Uno. Dos.", "<mark>Uno.</mark> Dos."), ("Solo uno", "<mark>Solo uno</mark>"),
            ("Uno. ==Dos== y ==tres==.", "Uno. <mark>Dos</mark> y <mark>tres</mark>."),
            ("El Dr. Paz habló. Fin", "<mark>El Dr. Paz habló.</mark> Fin"),
            ("<b>A</b>. ==<i>==", "&lt;b&gt;A&lt;/b&gt;. <mark>&lt;i&gt;</mark>"), ("2 == 2", "<mark>2 == 2</mark>")):
            self.assertEqual(str(app.resaltar(texto)), esperado)
        largo = "a" * 100 + ", " + "b" * 100 + ". Fin."
        self.assertEqual(str(app.resaltar(largo)), f"<mark>{'a' * 100}</mark>, {'b' * 100}. Fin.")
        self.assertEqual(app.sin_marcas("==Uno== y dos"), "Uno y dos")

    def test_sin_lecturas_la_web_sigue_en_pie(self):
        for tabla in (None, [], [TITULOS]):
            cliente = self.cliente(tabla)
            self.assertIn("van a aparecer acá", cliente.get("/opd/").text)
            self.assertNotIn("Ver cada pedido", cliente.get("/").text)

    def test_una_edicion_vieja_no_queda_en_la_portada(self):
        cliente = self.cliente([TITULOS, fila("sintesis", "Semana vieja", "2026-03-01", desde="2026-02-26 02:00")])
        self.assertNotIn("Semana vieja", cliente.get("/").text)
        self.assertIn("Semana vieja", cliente.get("/opd/").text)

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
