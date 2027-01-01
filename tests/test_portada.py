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

    def test_tres_en_hoy_y_diez_en_agenda(self):
        datos = tablas()
        for i in range(10):
            clave = f"otro{i}"
            datos["Temas"].append([clave, f"Asunto {i}", "Gestión pública"])
            datos["Notas"].append(nota(clave, "2026-03-15 09:00", clave))
        cliente = app.create_app(preparar(datos)).test_client()
        html = cliente.get("/").text
        self.assertEqual(html.count('href="/agenda/#tema-'), 3)
        self.assertIn('href="/agenda/#temas">Ver los 10 temas con más notas', html)
        self.assertNotIn("dibujos/politica.png", html)
        ranking = cliente.get("/agenda/").text.split('id="temas">')[1].split("</section>")[0]
        self.assertEqual(ranking.count('<li id="tema-') + ranking.count('<details class="resto">'), 10)

    def test_informe_semanal_sin_carpeta_privada(self):
        html = self.publico.get("/").text
        self.assertLess(html.index("¿Cuándo se vuelve política"), html.index('<article class="tapa">'))
        self.assertIn("Relevamiento del 15 de marzo de 2026 a las 10:00 h", html)
        self.assertNotIn("Domingo 15 de marzo de 2026 · 10:00 h", html)
        self.assertIn("/informe-semanal/", self.publico.get("/publicaciones/").text)
        informe = self.publico.get("/informe-semanal/").text
        self.assertIn("Resumen semanal", informe)
        self.assertIn("https://example.org/v", informe)

    def test_portada_distingue_marca_informe_y_cierre(self):
        for ruta in ("/", "/semana/"):
            html = self.publico.get(ruta).text
            encabezado, principal = html.split('<main id="contenido">')
            self.assertIn('class="pregunta">¿Cuándo se vuelve política una conversación?', encabezado)
            self.assertEqual(principal.count("<h1"), 1)
            self.assertNotIn("10:00", encabezado + principal.split('id="alcance"' if ruta == "/" else 'id="temas"')[0])
            self.assertIn("a las 10:00 h", principal.split('id="alcance"')[1])
        hoy = self.publico.get("/").text
        orden = [hoy.index(parte) for parte in ('class="tapa"', 'id="informe"', '<h2><a href="/dirigentes/1/">',
                                                '<h2><a href="/publicaciones/">', 'id="alcance"')]
        self.assertEqual(orden, sorted(orden))
        archivo = self.publico.get("/archivo/2026-03-15/").text
        self.assertIn("con cierre a las 10:00 h", archivo)

    def test_publicacion_propia_solo_en_portada_local(self):
        carpeta = self.raiz / "instance" / "informes"
        carpeta.mkdir(parents=True)
        (carpeta / "obra.toml").write_text(
            'titulo="Mi ensayo"\nfecha=2026-03-15\nbajada="Resumen"\ntexto="Texto"', encoding="utf-8")
        (carpeta / "obra.webp").write_bytes(b"imagen")
        html = self.local.get("/").text
        self.assertIn("/ilustraciones/obra.webp", html)
        self.assertLess(html.index("Los temas con más notas"), html.index("Mi ensayo"))
        self.assertNotIn("Mi ensayo", self.publico.get("/").text)
        archivo = self.local.get("/archivo/2026-03-15/").text
        self.assertNotIn("Mi ensayo", archivo)
        self.assertIn("Archivo de la agenda", archivo)
        self.assertNotIn("Los más nombrados", archivo)

    def test_revision_privada_exige_id_y_url(self):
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
        html = cliente.get("/dirigentes/").text
        self.assertIn("1 de las 2 notas", html)
        self.assertIn("solo se buscaron nombres en el título", html)
        self.assertIn("Título original", html)
        self.assertIn("https://example.org/a", html)
        self.assertNotIn("https://example.org/v", html)
        self.assertIn("solo se revisaron los títulos", self.publico.get("/dirigentes/").text)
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
        self.assertEqual(self.publico.get("/dirigentes/30/").status_code, 404)

    def test_revision_de_los_radares(self):
        hoja = tablas()
        hoja["Notas"][2][3] = "Llaryora viajó"
        hoja["Notas"].append(nota("b", "2026-03-14 11:00"))
        hoja["Notas"][-1][3] = "Passerini habló"
        hoja["Menciones"] = [["nota_id", "titulo", "titular", "texto"],
                             ["a", "Original", "luis_juez", "Martín Llaryora|Otra Persona"], ["b", "", "", ""]]
        datos = preparar(hoja)
        self.assertEqual(datos["avisos"], [])
        actores = menciones.calcular(datos, 3, datos["revision"])
        self.assertEqual((actores["revisadas"], actores["total"]), (2, 3))
        # «v» no fue revisada y suma por su título. «b» fue revisada sin menciones y no suma.
        self.assertEqual({f["nombre"]: (len(f["notas"]), f["titulares"]) for f in actores["filas"] if f["notas"]},
                         {"Martín Llaryora": (2, 1), "Luis Juez": (1, 1)})
        html = app.create_app(datos).test_client().get("/dirigentes/").text
        self.assertIn("2 de las 3 notas", html)
        self.assertIn("Original", html)

    def test_puente_sin_revision(self):
        for tabla in ([["nota_id", "titulo", "titular", "texto"]], []):
            datos = preparar({**tablas(), "Menciones": tabla})
            self.assertEqual(datos["revision"], {})
            self.assertIn("no entregó la revisión", datos["avisos"][-1])

    def test_nombres_en_titulos(self):
        casos = {"Juez federal ordenó una pericia": [], "Un plato siciliano": [], "Javier Calvo ganó": [],
                 "Avenida José Manuel de la Sota": [], "Tras Bornoroni y De Loredo": ["Rodrigo de Loredo", "Gabriel Bornoroni"],
                 "Quinteros: “Trabajamos”": ["Juan Pablo Quinteros"], "Según Calvo, hay fondos": ["Manuel Calvo"],
                 "El ministro Quinteros habló": ["Juan Pablo Quinteros"], "MARTÍN LLARYORA": ["Martín Llaryora"]}
        for titulo, esperados in casos.items():
            self.assertEqual([n for n, aparece in menciones.BUSCADORES.items() if aparece(titulo)], esperados, titulo)
