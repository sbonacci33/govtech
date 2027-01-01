"""Pruebas locales. No hacen solicitudes de red ni usan datos privados."""

import copy
import json
import logging
import unittest
from datetime import datetime
from unittest.mock import patch

import app
import evolucion
import menciones
from agenda import por_asunto, preparar, repartir, trayectorias
from hoja import fecha, palabra
from territorio import comparar, lugares_del_interior, ubicar

CORTE = "2026-03-15 10:00"


def tablas():
    return {
        "Cortes": [["hasta", "previstos", "revisados", "estado", "observacion"],
                   ["2026-03-14 10:00", 1, 1, "cerrado", ""],
                   [CORTE, 1, 1, "cerrado", "Alcance de prueba"],
                   ["2026-03-16 10:00", 1, 0, "abierto", ""]],
        "Medios": [["medio_id", "medio", "dominio", "activo", "sede_o_alcance"],
                   ["local", "Local", "example.org", "si", "Interior"]],
        "Temas": [["tema_id", "tema", "area"], ["agua", "Red de agua", "Servicios"], ["luz", "Luz", "Servicios"]],
        "Notas": [["nota_id", "publicada", "medio_id", "titulo", "url", "tema_id", "lectura", "verificada", "estado"],
                  nota("a", "2026-03-14 10:00"), nota("v", "2026-03-13 12:00")],
        "Fichas": [["hasta", "horas", "tema_id", "resumen", "fuentes", "estado"],
                   [CORTE, 24, "agua", "Resumen diario", "a", "una fuente"],
                   [CORTE, 168, "agua", "Resumen semanal", "a|v", "una fuente"]],
    }


def nota(clave, publicada, tema="agua", verificada="si", url=None, medio="local"):
    return [clave, publicada, medio, "Obras", url or f"https://example.org/{clave}", tema,
            "completa", verificada, "incluida"]


class ConPlanilla(unittest.TestCase):
    def setUp(self):
        self.hoja = tablas()

    def edicion(self):
        self.todo = preparar(self.hoja)
        return self.todo["ediciones"][0]


# El título cierra con el punto rojo.
TITULO = '<h1 class=""><span class="ultima">Título<i class="punto"></i></span></h1>'


class Conteo(ConPlanilla):
    def test_muestra(self):
        todo = preparar(json.loads((app.BASE / "datos/ejemplo.json").read_text(encoding="utf-8")))
        ultima = todo["ediciones"][0]
        self.assertEqual((ultima["dia"]["cantidad"], ultima["semana"]["cantidad"]), (8, 13))
        self.assertEqual(ultima["dia"]["temas"][0]["id"], "desempleo")
        self.assertTrue(all(t["resumen"] for p in ("dia", "semana") for t in ultima[p]["temas"]))
        self.assertEqual(todo["avisos"], [])

    def test_limites_de_la_ventana(self):
        self.hoja["Notas"] += [nota("b", "2026-03-08 10:00"), nota("c", CORTE), nota("d", "2026-03-08 09:59")]
        edicion = self.edicion()
        self.assertEqual((edicion["dia"]["cantidad"], edicion["semana"]["cantidad"]), (1, 3))

    def test_notas_sin_hora(self):
        # El corte es el 15 a las 10. El 14 completo cae en la semana; el 8 y el 15 quedan cortados.
        self.hoja["Notas"] += [nota(c, d, verificada="no") for c, d in (
            ("b", "2026-03-14"), ("c", "2026-03-14 00:00"), ("d", "2026-03-08"), ("e", "2026-03-15"))]
        edicion = self.edicion()
        self.assertEqual((edicion["dia"]["cantidad"], edicion["semana"]["cantidad"]), (1, 4))
        self.assertEqual(self.todo["avisos"], [])
        self.assertEqual(menciones.calcular(self.todo, 3, {})["total"], 4)
        self.hoja["Notas"].append(nota("f", "2026-03-14 11:00", verificada="no"))
        self.assertEqual(self.edicion()["semana"]["cantidad"], 4)
        self.assertIn("la hora de la nota no está verificada", self.todo["avisos"][0])
        html = app.create_app(self.todo).test_client().get("/temas/agua/").text
        self.assertIn("14\u00a0mar, sin hora informada", html)
        self.assertNotIn("a las 00:00", html)

    def test_orden(self):
        self.hoja["Notas"] += [nota("b", "2026-03-14 11:00", "luz"), nota("c", "2026-03-14 12:00", "luz")]
        temas = self.edicion()["dia"]["temas"]
        self.assertEqual([(t["id"], len(t["notas"])) for t in temas], [("luz", 2), ("agua", 1)])

    def test_partes_de_la_portada(self):
        temas = [{"id": str(i)} for i in range(13)]
        partes = {nombre: [t["id"] for t in lista] for nombre, lista in repartir(temas).items()}
        self.assertEqual(partes, {"destacados": list("01234"), "siguientes": list("56789")})

    def test_los_asuntos_incluyen_todos_los_temas(self):
        areas = ["Elecciones", "Instituciones", "Ambiente", "Área nueva", ""]
        asuntos = por_asunto([{"area": a, "notas": [1] * n} for n, a in enumerate(areas, start=1)])
        self.assertEqual([(a["nombre"], a["cantidad"], a["porcentaje"]) for a in asuntos],
                         [("Otros temas", 9, 60), ("Ambiente y clima", 3, 20), ("Política y gobierno", 3, 20)])

    def test_trayectoria_de_la_semana(self):
        # «a» cae justo en el inicio de las 24 horas y «v», un día antes.
        self.hoja["Notas"] += [nota("b", "2026-03-08 10:00"), nota("c", "2026-03-15 09:59", "luz")]
        caminos = trayectorias(self.edicion())
        self.assertEqual([t["cantidad"] for t in caminos["agua"]["tramos"]], [1, 0, 0, 0, 0, 1, 1])
        self.assertEqual((caminos["agua"]["dias"], caminos["agua"]["nuevo"], caminos["luz"]["nuevo"]), (3, False, True))

    def test_evolucion_no_queda_vacia_tras_el_cambio_de_medios(self):
        with patch.object(evolucion, "CAMBIO_DE_MUESTRA", CORTE):
            self.hoja["Cortes"].insert(1, ["2026-03-13 10:00", 1, 1, "cerrado", ""])
            self.hoja["Notas"].append(nota("b", "2026-03-13 09:00"))
            self.edicion()
            html = app.create_app(self.todo).test_client().get("/evolucion/").text
        self.assertIn("Estos gráficos llegan hasta el 14\u00a0mar", html)
        self.assertIn('class="columnas"', html)

    def test_informe_del_dia(self):
        def con(resumen, fuentes="a", hasta=CORTE):
            self.hoja = tablas()
            self.hoja["Fichas"].append([hasta, 24, "informe_diario", resumen, fuentes, "revisada"])
            return self.edicion()["informe"]
        self.assertEqual(con("Título\n\nBajada\nUno\n Dos "), {
            "titulo": "Título", "bajada": "Bajada", "parrafos": ["Uno", "Dos"], "fuentes": 1, "hasta": CORTE})
        self.assertEqual(self.todo["avisos"], [])
        cliente = app.create_app(self.todo).test_client()
        html = cliente.get("/").text
        self.assertIn(TITULO, html)
        self.assertIn("Escrito con inteligencia artificial", html)
        self.assertNotIn(TITULO, cliente.get("/semana/").text)
        # Una fuente de otra ventana o un texto sin bajada dejan un aviso y no se publican.
        for informe in (con("Título\nBajada", "a|v"), con("Solo título")):
            self.assertIsNone(informe)
            self.assertIn("informe del corte", self.todo["avisos"][-1])
        # El del día anterior ya no vale en el cierre de las 10.
        self.assertIsNone(con("Título\nBajada", hasta="2026-03-14 10:00"))
        self.assertNotIn("Escrito con inteligencia", app.create_app(self.todo).test_client().get("/").text)

    def test_informe_sigue_en_la_portada_despues_del_cierre_de_la_noche(self):
        self.hoja["Notas"].append(nota("n", "2026-03-15 20:00"))
        self.hoja["Cortes"].append(["2026-03-15 22:00", 1, 1, "cerrado", ""])
        self.hoja["Fichas"].append([CORTE, 24, "informe_diario", "Título\nBajada\nUno", "a", "revisada"])
        self.edicion()
        self.assertEqual([e["informe"]["hasta"] for e in self.todo["ediciones"][:2]], [CORTE, CORTE])
        html = app.create_app(self.todo).test_client().get("/").text
        self.assertIn(TITULO, html)
        self.assertIn("Con las notas hasta las 10:00 h", html)
        self.assertIn("son de un cierre posterior", html)

    def test_primera_oracion(self):
        for valor, esperada in (("Uno. Dos.", "Uno."), ("Habló el Dr. Paz. Después cerró.", "Habló el Dr. Paz."),
                                ("Votó Juan B. Justo. Dos.", "Votó Juan B. Justo."), ("Hubo 29 °C. Llovió.", "Hubo 29 °C."),
                                ("Sin punto", "Sin punto.")):
            self.assertEqual(app.primera_oracion(valor), esperada)

    def test_si_con_tilde_mayuscula_o_casilla(self):
        for valor in ("Sí", "SI", "VERDADERO", True, "TRUE"):
            self.assertEqual(palabra(valor), "si")
        self.hoja["Notas"].append(nota("b", "2026-03-14 11:00", verificada="Sí"))
        self.assertEqual(self.edicion()["dia"]["cantidad"], 2)

    def test_fechas(self):
        numero = (datetime(2026, 3, 15, 10) - datetime(1899, 12, 30)).total_seconds() / 86400
        for valor in (numero, "2026-03-15 10:00", "2026-03-15 10:00:00", "15/03/2026 10:00"):
            self.assertEqual(fecha(valor), CORTE)

    def test_identificadores_numericos(self):
        self.hoja["Notas"] = [self.hoja["Notas"][0], nota(1.0, "2026-03-14 11:00", url="https://example.org/1")]
        self.hoja["Notas"][1][3] = 2027
        self.hoja["Fichas"][1][4] = 1
        tema = self.edicion()["dia"]["temas"][0]
        self.assertEqual((tema["resumen"]["texto"], tema["notas"][0]["titulo"]), ("Resumen diario", "2027"))


class FilasConErrores(ConPlanilla):
    """Una fila mala queda afuera con su aviso y la edición sigue en pie."""

    def test_filas_malas(self):
        malas = [nota("m1", "ayer"), nota("m2", "2026-03-14 11:00", medio="otro"),
                 nota("m3", "2026-03-14 11:00", tema="otro"),
                 nota("m4", "2026-03-14 11:00", url="https://otro.com/x"),
                 nota("m5", "2026-03-14 11:00", url="javascript:alert(1)"),
                 nota("m6", "2026-03-14 11:00", url="https://example.org/a?utm_source=correo"),
                 nota("a", "2026-03-14 11:00", url="https://example.org/otra")]
        self.hoja["Notas"] += malas
        self.hoja["Temas"].append(["../fuera", "Tema", "x"])
        self.hoja["Cortes"].append(["2026-03-17 10:00", 1, 1, "Serrado", ""])
        self.hoja["Cortes"].append([CORTE, 1, 1, "cerrado", ""])
        self.assertEqual(self.edicion()["dia"]["cantidad"], 1)
        self.assertEqual(len(self.todo["avisos"]), len(malas) + 3)
        self.assertIn("Notas, fila 4: fecha ilegible «ayer».", self.todo["avisos"])

    def test_tema_sin_resumen(self):
        self.hoja["Notas"].append(nota("b", "2026-03-14 11:00", "luz"))
        temas = {t["id"]: t for t in self.edicion()["dia"]["temas"]}
        self.assertIsNone(temas["luz"]["resumen"])
        self.assertIn("falta el resumen de «luz»", self.todo["avisos"][0])

    def test_resumen_con_fuentes_ajenas_no_se_usa(self):
        self.hoja["Fichas"] = [self.hoja["Fichas"][0], [CORTE, 24, "agua", "Texto", "a | v", "revisada"]]
        edicion = self.edicion()
        self.assertIsNone(edicion["dia"]["temas"][0]["resumen"])
        self.assertEqual(edicion["semana"]["temas"][0]["resumen"]["texto"], "Texto")

    def test_la_semana_usa_resumenes_diarios(self):
        self.hoja["Fichas"].pop()
        self.assertEqual(self.edicion()["semana"]["temas"][0]["resumen"]["texto"], "Resumen diario")

    def test_dos_cierres_en_un_dia(self):
        self.hoja["Cortes"].append(["2026-03-15 22:00", 1, 1, "parcial", ""])
        self.hoja["Notas"].append(nota("n", "2026-03-15 18:00"))
        self.assertEqual(self.edicion()["dia_id"], "2026-03-15-2200")
        self.assertEqual([e["dia_id"] for e in self.todo["ediciones"]][1], "2026-03-15")
        # La dirección depende de la hora del corte y no de los otros cortes del día.
        del self.hoja["Cortes"][2]
        self.assertEqual(self.edicion()["dia_id"], "2026-03-15-2200")

    def test_una_edicion_pasada_queda_fija(self):
        self.hoja["Cortes"].append(["2026-03-16 10:00", 1, 1, "cerrado", ""])
        self.hoja["Notas"][0] = self.hoja["Notas"][0] + ["cargada"]
        self.hoja["Notas"] += [nota("b", "2026-03-15 09:00") + ["2026-03-15 10:20"],
                               nota("c", "2026-03-15 09:30") + ["2026-03-16 10:20"],
                               nota("d", "2026-03-15 11:00") + ["2026-03-16 10:20"]]
        ultima = self.edicion()
        self.assertEqual((ultima["dia"]["cantidad"], ultima["semana"]["cantidad"]), (1, 5))
        self.assertEqual(self.todo["ediciones"][1]["dia"]["cantidad"], 2)
        self.assertEqual(len(self.todo["temas"]["agua"]["notas"]), 5)

    def test_amp_es_la_misma_nota(self):
        self.hoja["Notas"].append(nota("amp", "2026-03-14 11:00", url="https://example.org/a/amp"))
        self.assertEqual(self.edicion()["dia"]["cantidad"], 1)

    def test_corte_sin_notas_deja_el_anterior(self):
        self.hoja["Cortes"].append(["2026-03-18 10:00", 1, 1, "cerrado", ""])
        self.assertEqual(self.edicion()["dia_id"], "2026-03-15")

    def test_cambios_en_el_panel_de_medios(self):
        self.hoja["Medios"][1][3] = "no"
        self.hoja["Medios"].append(["nuevo", "Nuevo", "nuevo.org", "si", "Capital"])
        self.assertEqual(self.edicion()["dia"]["cantidad"], 1)
        self.assertEqual([m["nombre"] for m in self.todo["medios"]], ["Nuevo"])

    def test_planilla_sin_columnas_o_sin_cortes(self):
        for pestana in ("Notas", "Cortes"):
            hoja = copy.deepcopy(self.hoja)
            hoja[pestana] = hoja[pestana][:1] if pestana == "Cortes" else [["otra"]]
            with self.assertRaises(ValueError):
                preparar(hoja)


class Territorio(unittest.TestCase):
    def test_ubicar(self):
        casos = {
            "capital": ("Córdoba capital", "Capital", "Accesos a Córdoba capital"),
            "interior": ("Río Cuarto", "Sur de Córdoba", "San Francisco y Morteros", "Río Cuarto y sur provincial"),
            "varias": ("Provincia de Córdoba", "Córdoba", "Gran Córdoba", "Capital e interior",
                       "Río Cuarto y Córdoba capital", "Córdoba y otras provincias", "Alcance nacional"),
            "": ("", " ", "Buenos Aires", "Rosario y Santa Fe"),
        }
        for zona, lugares in casos.items():
            for lugar in lugares:
                self.assertEqual(ubicar(lugar), zona, lugar)

    def test_comparar(self):
        notas = [{"tema": t, "lugar": lugar, "zona": ubicar(lugar)} for t, lugar in (
            ("agua", "Capital"), ("luz", "Río Cuarto"), ("luz", "Río Cuarto y Morteros"), ("agua", ""))]
        temas = [{"id": "agua", "nombre": "Agua", "area": "Ambiente"}, {"id": "luz", "nombre": "Luz", "area": "Servicios públicos"}]
        zonas = comparar(notas, temas)
        self.assertEqual((zonas["total"], zonas["sin_dato"]), (3, 1))
        self.assertEqual([z["cantidad"] for z in zonas["zonas"]], [1, 2, 0])
        self.assertEqual(zonas["zonas"][1]["temas"], [{"id": "luz", "nombre": "Luz", "area": "Servicios públicos", "cantidad": 2}])
        self.assertEqual(lugares_del_interior(notas), [("Río Cuarto", 2), ("Morteros", 1)])
        self.assertIsNone(comparar(notas[-1:], temas))
        self.assertEqual(ubicar("Ruta nacional 19"), "interior")
        self.assertEqual(lugares_del_interior([{"lugar": "Río Cuarto y Buenos Aires"}]), [("Río Cuarto", 1)])


class Evolucion(ConPlanilla):
    def test_compara_cierres_de_la_misma_hora(self):
        self.hoja["Cortes"].append(["2026-03-15 22:00", 1, 1, "parcial", ""])
        self.hoja["Cortes"][1][4] = "Reconstrucción histórica"
        self.hoja["Notas"].append(nota("n", "2026-03-15 18:00"))
        ediciones = preparar(self.hoja)["ediciones"]
        noche, dia, _ = ediciones
        self.assertEqual([e["dia_id"] for e in evolucion.recorrido(ediciones, dia)], ["2026-03-14", "2026-03-15"])
        self.assertEqual(len(evolucion.recorrido(ediciones, noche)), 1)
        puntos = evolucion.notas_por_edicion(evolucion.recorrido(ediciones, dia))
        self.assertEqual([(p["cantidad"], p["alto"], p["reconstruida"]) for p in puntos],
                         [(1, 100.0, True), (1, 100.0, False)])

    def test_misma_escala(self):
        tramo = [{"dia_id": "x", "corte": CORTE, "reconstruida": False, "dia": {"temas": [
            {"id": "a", "area": "A", "notas": [1, 2, 3, 4]}, {"id": "b", "area": "B", "notas": [1]}]}}]
        series = evolucion.comparables(tramo, {c: evolucion.notas_del_tema(c) for c in ("a", "b", "z")})
        self.assertEqual([series[c][0]["alto"] for c in ("a", "b", "z")], [100.0, 25.0, 0.0])


class Memoria(unittest.TestCase):
    def test_conserva_la_ultima_lectura_buena(self):
        memoria = app.Memoria()
        with patch("app.cargar", return_value="buena") as cargar, patch("app.monotonic", return_value=1):
            self.assertEqual([memoria.leer(None), memoria.leer(None)], ["buena"] * 2)
            cargar.assert_called_once()
        with patch("app.cargar", side_effect=RuntimeError("sin red")) as cargar, \
                patch("app.monotonic", return_value=1000), self.assertLogs("prueba") as registro:
            for _ in range(10):
                self.assertEqual(memoria.leer(logging.getLogger("prueba")), "buena")
            cargar.assert_called_once()
        self.assertEqual(len(registro.output), 1)
