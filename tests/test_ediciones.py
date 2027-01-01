"""Controles para la portada, los períodos públicos y los textos editoriales."""

import os
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import app
import ediciones
import exportar
import lecturas
import menciones
import territorio
from agenda import preparar
from tests.test_agenda import nota, tablas
from tests.test_sitio import LIMPIO


class Periodos(TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, LIMPIO))
        hoja = tablas()
        for clave, fecha in (("mes", "2026-02-13 10:00"), ("fuera", "2026-02-13 09:59"),
                             ("tres", "2026-03-12 10:00"), ("sin", "2026-03-10"),
                             ("limite", "2026-03-15 10:00")):
            hoja["Notas"].append(nota(clave, fecha, verificada="no" if clave == "sin" else "si"))
        hoja["Notas"][1][3] = "Habló Daniel Passerini"
        hoja["Notas"][2][3] = "Habló Luis Juez"
        self.datos = preparar(hoja)
        self.cliente = app.create_app(self.datos).test_client()

    def test_hoy_y_agenda_tienen_consultas_distintas(self):
        hoy = self.cliente.get("/").text
        nav = hoy.split('<nav aria-label="Secciones">')[1].split("</nav>")[0]
        self.assertIn('aria-current="page">Hoy', nav)
        self.assertIn('href="/agenda/"', nav)
        for nombre in ("Evolución", "Archivo"):
            self.assertNotIn(nombre, nav)
        self.assertIn("Los más nombrados en los medios en 24 horas", hoy)
        self.assertIn("Daniel Passerini", hoy)
        self.assertNotIn("Luis Juez", hoy)
        self.assertEqual(re.findall(r">([^<]+)</a>", nav), ["Hoy", "Agenda", "Dirigentes", "OPD", "Informes"])
        self.assertIn("Luis Juez", self.cliente.get("/dirigentes/").text)
        self.assertNotIn("Período de agenda", hoy)
        for ruta, nombre in (("/agenda/", "24 horas"), ("/semana/", "7 días"), ("/agenda/mes/", "30 días")):
            html = self.cliente.get(ruta).text
            self.assertIn('aria-current="page">Agenda', html)
            self.assertIn('aria-current="page">Temas', html)
            self.assertIn(f'aria-current="page">{nombre}', html)
            self.assertNotIn('class="tapa"', html)

    def test_mismos_originales_en_cada_ventana(self):
        e = self.datos["ediciones"][0]
        self.assertNotIn("mes", self.datos["ediciones"][-1])
        for periodo, dias, claves in (("dia", 1, {"a"}), ("semana", 7, {"a", "v", "tres", "sin"}),
                                      ("mes", 30, {"a", "v", "tres", "sin", "mes"})):
            self.assertEqual({n["id"] for n in app.notas_de(e[periodo])}, claves)
            self.assertEqual(e[periodo]["cantidad"], len(claves))
            self.assertEqual(menciones.calcular(self.datos, dias, {})["total"], len(claves))
            self.assertEqual({n["id"] for n in territorio.ventana(self.datos, dias)["notas"]}, claves)
        self.assertIn("período completo", self.cliente.get("/agenda/mes/").text)

    def test_rutas_estaticas_y_territorio(self):
        rutas = set(exportar.rutas(self.datos, []))
        for ruta in ("/agenda/", "/semana/", "/agenda/mes/", "/dirigentes/1/", "/menciones/1/",
                     "/territorio/3/", "/territorio/", "/territorio/30/"):
            self.assertIn(ruta, rutas)
            self.assertEqual(self.cliente.get(ruta).status_code, 200)
        self.assertEqual(self.cliente.get("/territorio/9/").status_code, 404)
        self.assertIn("3 notas de 1 medio", self.cliente.get("/territorio/3/").text)
        self.assertIn("30 días completos", self.cliente.get("/territorio/30/").text)

    def test_cada_asunto_abre_las_fuentes_de_la_ventana_elegida(self):
        for ruta, cantidad in (("/agenda/", 1), ("/semana/", 4), ("/agenda/mes/", 5)):
            agrupadas = self.cliente.get(ruta).text.split('id="asuntos">')[1].split("</section>")[0]
            self.assertEqual(agrupadas.count('href="https://example.org/'), cantidad)
            self.assertNotIn("https://example.org/fuera", agrupadas)

    def test_apertura_con_empate(self):
        actores = menciones.calcular(self.datos, 3, {})
        lectura = menciones.apertura(actores, self.datos["temas"])
        self.assertIn("comparten", lectura)
        self.assertIn("Luis Juez", lectura)
        self.assertIn("Daniel Passerini", lectura)


class Textos(TestCase):
    def setUp(self):
        self.carpeta = Path(self.enterContext(TemporaryDirectory()))
        self.ruta = self.carpeta / "2026-03-15.toml"
        self.texto = ('titulo = "Una historia"\nfecha = 2026-03-15\ncorte = "2026-03-15 10:00"\n'
                      'bajada = "Una lectura"\ntexto = "Primer párrafo.\\nSegundo párrafo."\n')
        self.datos = preparar(tablas())
        self.actual = self.datos["ediciones"][0]

    def test_resumen_solo_con_fuentes_de_su_cierre(self):
        for clave, valida in (("a", True), ("v", False), ("otra", False)):
            self.ruta.write_text(self.texto + f'fuentes = ["https://example.org/{clave}"]', encoding="utf8")
            resumen = ediciones.resumen_diario(self.datos, self.actual, self.carpeta)
            self.assertEqual(bool(resumen), valida)
            if valida:
                self.assertEqual(len(resumen["parrafos"]), 2)
                self.assertEqual(resumen["originales"][0]["id"], "a")
                noche = {**self.actual, "corte": "2026-03-15 22:00"}
                self.assertIsNone(ediciones.resumen_diario(self.datos, noche, self.carpeta))
        self.ruta.write_text("incompleto", encoding="utf8")
        self.assertIsNone(ediciones.resumen_diario(self.datos, self.actual, self.carpeta))

    def test_semanal_exige_fecha_y_fuentes_y_no_se_mezcla_con_ejemplos(self):
        (self.carpeta / "informes").mkdir()
        ruta = self.carpeta / "informes" / "semana-2026-03-15.toml"
        texto = self.texto + 'serie = "semanal"\n'
        fuente = '[[fuentes]]\nnombre = "Local"\nurl = "https://example.org/a"'
        for invalido in (texto, texto + fuente.replace("https:", "http:"), (texto + fuente).replace("10:00", "9:00"),
                         (texto + fuente).replace('fecha = 2026-03-15', 'fecha = 2026-03-16')):
            ruta.write_text(invalido, encoding="utf8")
            self.assertRaises(ValueError, lecturas.leer, ruta)
        ruta.write_text(texto + fuente, encoding="utf8")
        self.assertEqual(lecturas.publicaciones(True, self.carpeta), ([], []))
        semanal = lecturas.publicaciones(False, self.carpeta)[0][0]
        self.assertEqual(ediciones.periodo_semanal(semanal["corte"]), "2026-03-08 10:00")
        self.assertEqual(semanal["tipo"], "La semana en los medios")

    def test_validar_todas_las_ediciones_guardadas(self):
        piezas, errores = lecturas.publicaciones(False)
        self.assertFalse(errores)
        semana = next(p for p in piezas if p.get("serie") == "semanal")
        self.assertTrue(semana["fuentes"])
        with patch("app.con_muestra", return_value=False):
            cliente = app.create_app(self.datos).test_client()
            pagina = f'/informes/{semana["id"]}/'
            for ruta in ("/", "/publicaciones/"):
                self.assertIn(pagina, cliente.get(ruta).text)
            html = cliente.get(pagina).text
            self.assertIn('Publicado el <time', html)
            self.assertIn('id="semanal"', cliente.get("/metodologia/").text)
        for ruta in (lecturas.PUBLICACIONES / "resumenes").glob("*.toml"):
            with self.subTest(archivo=ruta.name):
                self.assertTrue(ediciones.leer_resumen(ruta)["urls"])
