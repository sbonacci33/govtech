"""Ediciones periodísticas. Las horas de corte son locales de Córdoba."""
from datetime import date, datetime, timedelta
from pathlib import Path
import tomllib

from hoja import FECHA
from lecturas import PUBLICACIONES, enlace_valido


def leer_resumen(ruta):
    entrada = tomllib.loads(Path(ruta).read_text(encoding="utf-8-sig"))
    cierre = datetime.strptime(entrada["corte"], FECHA)
    fecha = date.fromisoformat(str(entrada["fecha"]))
    if cierre.strftime(FECHA) != entrada["corte"] or fecha < cierre.date() or Path(ruta).stem != cierre.date().isoformat():
        raise ValueError("La fecha del archivo no coincide con la del cierre.")
    parrafos = [linea.strip() for linea in entrada["texto"].splitlines() if linea.strip()]
    urls = entrada["fuentes"]
    if not (entrada["titulo"].strip() and entrada["bajada"].strip() and parrafos
            and isinstance(urls, list) and urls and all(enlace_valido(u) for u in urls)):
        raise ValueError("Resumen incompleto o sin enlaces válidos.")
    return {"titulo": entrada["titulo"], "bajada": entrada["bajada"], "hasta": entrada["corte"],
            "fecha": fecha.isoformat(), "parrafos": parrafos, "urls": list(dict.fromkeys(urls))}


def resumen_diario(todo, edicion, carpeta=PUBLICACIONES / "resumenes"):
    """No arrastrar un texto a otro día ni mezclar sus fuentes con las del cierre nocturno."""
    ruta = carpeta / (edicion["corte"][:10] + ".toml")
    if ruta.is_file():
        try:
            texto = leer_resumen(ruta)
            origen = next(e for e in todo["ediciones"] if e["corte"] == texto["hasta"])
            notas = {n["url"]: n for t in origen["dia"]["temas"] for n in t["notas"]}
            if texto["hasta"] == edicion["corte"] and set(texto["urls"]) <= notas.keys():
                return {**texto, "originales": [notas[u] for u in texto["urls"]],
                        "fuentes": len(texto["urls"])}
        except (ValueError, OSError, KeyError, TypeError, AttributeError, StopIteration):
            pass  # Un archivo incompleto no desplaza la última ficha válida.
    ficha = edicion.get("informe")
    if ficha and ficha["hasta"][:10] == edicion["corte"][:10]:
        return ficha
    return None


def sinopsis(temas):
    """Cuando falta edición firmada, conservar el panorama basado en las fichas verificadas."""
    return [t for t in temas[:5] if t.get("resumen")]


def periodo_semanal(corte):
    return (datetime.strptime(corte, FECHA) - timedelta(days=7)).strftime(FECHA)
