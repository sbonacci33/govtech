import re
import unittest
from pathlib import Path

from agenda import ASUNTOS, dibujo, tema_de_tapa

RAIZ = Path(__file__).resolve().parent.parent


class Dibujos(unittest.TestCase):
    def test_cada_asunto_y_cada_seccion_tienen_su_imagen(self):
        nombres = {dibujo(area) for areas in ASUNTOS.values() for area in areas}
        self.assertEqual(len(nombres - {"agenda"}), len(ASUNTOS))
        self.assertEqual(dibujo("Área nueva"), "agenda")
        for nombre in nombres | {"agenda", "dirigentes", "opd", "informes"}:
            self.assertTrue((RAIZ / "static" / "dibujos" / f"{nombre}.png").is_file(), nombre)

    def test_urna_solo_para_elecciones(self):
        self.assertEqual(dibujo("Elecciones"), "politica")
        for area in ("Gestión pública", "Instituciones", "Participación ciudadana"):
            self.assertEqual(dibujo(area), "agenda")

    def test_la_tapa_ilustra_el_tema_del_titulo(self):
        temas = [{"nombre": "Pronóstico del viernes"}, {"nombre": "Crimen del abogado"}]
        self.assertEqual(tema_de_tapa("El crimen que conmovió a la ciudad", temas), temas[1])
        self.assertEqual(tema_de_tapa("Sin relación", temas), temas[0])

    def test_cada_seccion_tiene_un_color_propio(self):
        estilos = (RAIZ / "static" / "estilos.css").read_text(encoding="utf-8")
        tonos = re.findall(r"^\.s-\w+ \{ --resaltador: (#\w+)", estilos, re.M)
        self.assertEqual((len(tonos), len(set(tonos))), (4, 4))


if __name__ == "__main__":
    unittest.main()
