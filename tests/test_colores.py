import re
import unittest
from pathlib import Path

from agenda import ASUNTOS, COLORES, color, color_de_texto

ESTILOS = (Path(__file__).resolve().parent.parent / "static" / "estilos.css").read_text(encoding="utf-8")


class Colores(unittest.TestCase):
    def test_cada_asunto_tiene_un_color_propio_y_definido(self):
        tonos = [re.search(rf"\.{c} \{{ --resaltador: (#\w+)", ESTILOS).group(1) for c in [*COLORES.values(), "c-otros"]]
        self.assertEqual(len(set(tonos)), len(ASUNTOS) + 1)
        self.assertEqual(color("Elecciones"), "c-politica")
        self.assertEqual(color("Área nueva"), "c-otros")

    def test_el_parrafo_toma_el_color_de_la_noticia_que_mas_se_parece(self):
        temas = {"a": {"nombre": "Tormenta con granizo", "area": "Ambiente"},
                 "b": {"nombre": "Paritaria docente", "area": "Educación"}}
        notas = [{"titulo": "Granizo en la capital por una tormenta", "tema": "a"},
                 {"titulo": "Los docentes aceptaron la paritaria", "tema": "b"}]
        self.assertEqual(color_de_texto("La tormenta dejó granizo.", notas, temas), "c-ambiente")
        self.assertEqual(color_de_texto("El gremio docente cerró la paritaria.", notas, temas), "c-comunidad")
        # Una sola palabra en común no alcanza: queda el amarillo general.
        self.assertEqual(color_de_texto("Hubo una tormenta política.", notas, temas), "")
        self.assertEqual(color_de_texto("Sin relación.", [], temas), "")


if __name__ == "__main__":
    unittest.main()
