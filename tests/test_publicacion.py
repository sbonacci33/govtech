"""Pruebas de exportación con datos sintéticos. No usan cuentas, planillas ni red."""
import io
import json
import os
import secrets
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import evolucion
import exportar
from agenda import preparar
from hoja import descargar
from tests.test_agenda import tablas

ENLACE = "https://script.google.com/macros/s/ejemplo/exec"


class Publicacion(unittest.TestCase):
    def setUp(self):
        self.clave = secrets.token_hex(32)
        self.enterContext(patch.dict(os.environ, {"SINTESIS_CLAVE": self.clave, "SINTESIS_ENLACE": ENLACE}))
        self.hoja = tablas()
        self.hoja["Menciones"] = [["nota_id", "titulo", "titular", "texto"], ["a", "Obras", "", ""]]

    def test_pedido_sin_clave_en_url(self):
        with patch("hoja.urlopen", return_value=io.BytesIO(json.dumps(self.hoja).encode())) as abrir:
            self.assertEqual(descargar(ENLACE), self.hoja)
        req = abrir.call_args.args[0]
        self.assertEqual(req.get_method(), "POST")
        self.assertEqual(req.full_url, ENLACE)
        self.assertEqual(json.loads(req.data)["clave"], self.clave)

    def test_configuracion_incompleta(self):
        with patch("hoja.urlopen") as abrir:
            with self.assertRaises(RuntimeError):
                descargar("https://example.org/exec")
            os.environ.pop("SINTESIS_CLAVE")
            with self.assertRaises(RuntimeError):
                descargar(ENLACE)
            abrir.assert_not_called()

    def test_faltan_menciones(self):
        for datos in (tablas(), {**tablas(), "Menciones": [self.hoja["Menciones"][0]]}):
            with patch("hoja.urlopen", return_value=io.BytesIO(json.dumps(datos).encode())):
                with self.assertRaises(RuntimeError):
                    descargar(ENLACE)

    def test_no_exporta_observaciones_ni_campos_operativos(self):
        self.hoja["Cortes"][2][-1] = "NOTA_INTERNA_DE_CONTROL"
        self.hoja["Notas"][0].append("cargada")
        self.hoja["Notas"][1].append("2026-03-15 11:19")
        with tempfile.TemporaryDirectory() as carpeta:
            destino = Path(carpeta) / "dist"
            exportar.exportar(destino, preparar(self.hoja))
            for archivo in destino.rglob("*"):
                if archivo.suffix in (".html", ".json"):
                    salida = archivo.read_text(encoding="utf-8")
                    for texto in ("NOTA_INTERNA_DE_CONTROL", "2026-03-15 11:19", self.clave, ENLACE):
                        self.assertNotIn(texto, salida, archivo)
            publico = json.loads((destino / "datos.json").read_text())
            self.assertEqual(set(publico), {"corte", "estado", "previstos", "revisados", "dia", "semana"})
            self.assertEqual(set(publico["semana"]), {"cantidad", "medios"})

    def test_evolucion_separa_las_muestras(self):
        cortes = [{"corte": t} for t in ["2026-12-28 22:00","2026-12-29 10:00",
                                        "2026-12-29 22:00","2026-12-30 10:00"]]
        for c in cortes:
            self.assertEqual(evolucion.recorrido(cortes,c), [c])

    def test_turnos_de_cordoba_incluso_despues_de_medianoche(self):
        for hora, esperado in [(0, "2026-12-31 22:00"), (9, "2026-12-31 22:00"),
                               (10, "2027-01-01 10:00"), (21, "2027-01-01 10:00"),
                               (22, "2027-01-01 22:00"), (23, "2027-01-01 22:00")]:
            ahora = datetime(2027, 1, 1, hora, tzinfo=exportar.CORDOBA)
            self.assertEqual(exportar.ultimo_turno(ahora).strftime("%Y-%m-%d %H:%M"), esperado)

    def test_programada_espera_el_nuevo_cierre(self):
        datos = preparar(self.hoja)  # Último cierre válido a las 10. El abierto se ignora.
        for hora, debe_generar in [(11, True), (12, True), (22, False), (23, False)]:
            with self.subTest(hora=hora), patch.dict(os.environ, GITHUB_EVENT_NAME="schedule"), \
                    patch("exportar.sitio.cargar", return_value=datos), \
                    patch("exportar.datetime", wraps=datetime) as reloj, \
                    patch("exportar.exportar", return_value=1) as generar, patch("builtins.print"):
                reloj.now.return_value = datetime(2026, 3, 15, hora, 35, tzinfo=exportar.CORDOBA)
                self.assertEqual(exportar.principal(["--preparar"]), 0)
                self.assertEqual(generar.called, debe_generar)

    def test_datos_atrasados_o_sin_revision_frenan_el_envio(self):
        casos = [(15, 12, self.hoja, 0), (15, 12, tablas(), 1),
                 (15, 9, self.hoja, 1), (16, 12, self.hoja, 1)]
        for dia, hora, fuente, esperado in casos:
            with patch("exportar.sitio.cargar", return_value=preparar(fuente)), \
                    patch("exportar.datetime", wraps=datetime) as reloj, \
                    patch("exportar.exportar",return_value=1) as generar, patch("builtins.print"):
                reloj.now.return_value = datetime(2026,3,dia,hora,tzinfo=exportar.CORDOBA)
                self.assertEqual(exportar.principal(["--preparar"]), esperado)
                self.assertEqual(generar.call_count, int(esperado == 0))
