"""Reglas de conteo. Todas las horas son locales de Córdoba."""

import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from unicodedata import normalize

from hoja import FECHA, en_ventana, exigir, limpiar
from menciones import desde_tabla

PERIODOS = {"dia": 24, "semana": 168, "mes": 720}
DESTACADOS, LISTADOS = 5, 5
# El informe del día es una fila más de Fichas: la primera línea es el título, la segunda la bajada
# y las demás, los párrafos. Se escribe a las 12 con las notas del cierre de las 10.
INFORME = "informe_diario"
# Palabras que están en cualquier noticia y no dicen de qué trata.
VACIAS = set("cordob rio cuarto villa maria provin ciudad capita interi sobre para desde hasta entre como este esta "
             "estos estas pero porque cuando donde tras ante contra tambie segun nota notas medio medios tema temas "
             "anos diciem enero jueves vierne martes lunes sabado doming mierco cada otra otro mismo cinco cuatro "
             "fueron tiene sera seran hubo todo todos mas".split())
# Las áreas de la planilla, agrupadas para leer de un vistazo de qué se habló.
ASUNTOS = {
    "Política y gobierno": {"Elecciones", "Instituciones", "Gestión pública", "Participación ciudadana"},
    "Seguridad, justicia y derechos": {"Seguridad", "Justicia", "Derechos humanos"},
    "Economía, trabajo y producción": {"Economía", "Trabajo", "Producción", "Turismo"},
    "Servicios, obras y transporte": {"Servicios públicos", "Obras públicas", "Transporte"},
    "Salud, educación y comunidad": {"Salud", "Educación", "Cultura", "Comunidad"},
    "Ambiente y clima": {"Ambiente"},
}
# El color de resaltador de cada asunto. El tono se define en static/estilos.css, en la clase con ese nombre.
COLORES = dict(zip(ASUNTOS, ("c-politica", "c-seguridad", "c-economia", "c-servicios", "c-comunidad", "c-ambiente")))


def asunto_de(area):
    return next((a for a, areas in ASUNTOS.items() if area in areas), "Otros temas")


def color(area):
    return COLORES.get(asunto_de(area), "c-otros")


def palabras(texto):
    """Las palabras que distinguen a un texto, sin tildes y cortadas para que «sueldo» encuentre a «sueldos»."""
    plano = normalize("NFD", texto.casefold()).encode("ascii", "ignore").decode()
    return {p[:6] for p in re.findall(r"[a-z]{4,}", plano)} - VACIAS


def color_de_texto(texto, notas, temas):
    """El color del asunto de un párrafo: el de la noticia citada con la que comparte más palabras.

    Pesan más las palabras que están en pocas noticias. Si ninguna se parece lo suficiente, queda el amarillo general.
    """
    bolsas = [(palabras(f"{n['titulo']} {temas[n['tema']]['nombre']}"), n) for n in notas]
    veces = Counter(p for bolsa, _ in bolsas for p in bolsa)
    buscadas, mejor = palabras(texto), (0, "")
    for bolsa, nota in bolsas:
        comunes = bolsa & buscadas
        if len(comunes) > 2:
            mejor = max(mejor, (sum(1 / veces[p] for p in comunes), nota["tema"]))
    return color(temas[mejor[1]]["area"]) if mejor[1] else ""


def elegir_resumen(fichas, tema, periodo, corte, notas):
    """Usa un resumen solo si todas sus fuentes están entre las notas que se muestran.

    Prefiere el del mismo corte y período. Si falta, sirve el más reciente que cumpla
    la regla: la semana puede apoyarse en los resúmenes diarios.
    """
    ids = {n["id"] for n in notas}
    validas = [f for f in fichas
               if f["tema"] == tema and f["hasta"] <= corte and f["fuentes"] <= ids]
    if not validas:
        return None
    horas = str(PERIODOS[periodo])
    ficha = max(validas, key=lambda f: (f["hasta"], f["horas"] == horas))
    citados = {n["medio"] for n in notas if n["id"] in ficha["fuentes"]}
    return {"texto": ficha["texto"], "hasta": ficha["hasta"], "una_fuente": len(citados) == 1}


def calcular_periodo(base, corte, periodo, siguiente=None):
    """Toma la ventana [corte - horas, corte) y ordena los temas por cobertura.

    Una edición queda fija con el corte siguiente: las notas cargadas después no la modifican.
    """
    cierre = datetime.strptime(corte, FECHA)
    desde = (cierre - timedelta(hours=PERIODOS[periodo])).strftime(FECHA)
    ayer = (cierre - timedelta(hours=24)).strftime(FECHA)
    notas = sorted((n for n in base["notas"] if en_ventana(n, desde, corte)
                    and not (siguiente and n["cargada"] >= siguiente)),
                   key=lambda n: n["fecha"], reverse=True)
    grupos = defaultdict(list)
    for nota in notas:
        grupos[nota["tema"]].append(nota)

    temas = [{
        **base["temas"][clave], "notas": articulos,
        "medios": len({a["medio"] for a in articulos}),
        "resumen": elegir_resumen(base["fichas"], clave, periodo, corte, articulos),
    } for clave, articulos in grupos.items()]
    # Con igualdad de notas, medios y fecha, el nombre fija un orden reproducible.
    temas.sort(key=lambda t: t["nombre"].casefold())
    temas.sort(key=lambda t: (len(t["notas"]), t["medios"], t["notas"][0]["fecha"]), reverse=True)
    return {"desde": desde, "cantidad": len(notas), "medios": len({n["medio"] for n in notas}),
            "ultimas_24": sum(n["fecha"] >= ayer for n in notas), "temas": temas}


def repartir(temas):
    """Ordena la portada: los temas con resumen a la vista y los que siguen en cobertura."""
    corte = DESTACADOS + LISTADOS
    return {"destacados": temas[:DESTACADOS], "siguientes": temas[DESTACADOS:corte]}


def por_asunto(temas):
    """Suma las notas de cada grupo de áreas. Un área nueva va a «Otros temas» hasta que se la asigne."""
    grupos = defaultdict(list)
    for tema in temas:
        grupos[asunto_de(tema["area"])].append(tema)
    total = sum(len(t["notas"]) for t in temas) or 1
    filas = [{"nombre": nombre, "temas": lista, "cantidad": sum(len(t["notas"]) for t in lista)}
             for nombre, lista in grupos.items()]
    for fila in filas:
        fila["porcentaje"] = round(100 * fila["cantidad"] / total)
    return sorted(filas, key=lambda f: (-f["cantidad"], f["nombre"]))


def trayectorias(edicion):
    """Las notas de cada tema en los siete tramos de 24 horas de la semana, del más viejo al más nuevo."""
    cierre = datetime.strptime(edicion["corte"], FECHA)
    salida = {}
    for tema in edicion["semana"]["temas"]:
        tramos = [0] * 7
        for nota in tema["notas"]:
            atras = cierre - datetime.strptime(nota["fecha"], FECHA)
            # El inicio de la ventana es inclusivo: 24 horas justas atrás todavía es el último tramo.
            tramos[6 - min(6, max(0, -(-atras // timedelta(days=1)) - 1))] += 1
        maximo = max(tramos)
        salida[tema["id"]] = {"dias": sum(c > 0 for c in tramos), "nuevo": not any(tramos[:6]),
                              "tramos": [{"cantidad": c, "alto": round(100 * c / maximo)} for c in tramos]}
    return salida


def elegir_informe(base, corte):
    """El informe más reciente de las 24 horas previas al cierre, solo si sus fuentes son de su propia ventana.

    Se escribe una vez por día, sobre el cierre de las 10. Por eso sigue en la portada después del de las 22.
    """
    desde = (datetime.strptime(corte, FECHA) - timedelta(hours=24)).strftime(FECHA)
    candidatas = [f for f in base["fichas"]
                  if f["tema"] == INFORME and f["horas"] == "24" and desde < f["hasta"] <= corte]
    # Con el mismo cierre vale la última fila: el orden de la planilla se conserva al invertir y ordenar.
    for ficha in sorted(reversed(candidatas), key=lambda f: f["hasta"], reverse=True):
        inicio = (datetime.strptime(ficha["hasta"], FECHA) - timedelta(hours=24)).strftime(FECHA)
        ids = {n["id"] for n in base["notas"] if en_ventana(n, inicio, ficha["hasta"])}
        titulo, *cuerpo = [linea.strip() for linea in ficha["texto"].splitlines() if linea.strip()]
        if cuerpo and ficha["fuentes"] <= ids:
            return {"titulo": titulo, "bajada": cuerpo[0], "parrafos": cuerpo[1:],
                    "fuentes": len(ficha["fuentes"]), "hasta": ficha["hasta"]}
    return None


def preparar(tablas):
    """Arma todas las ediciones publicables, de la más nueva a la más vieja."""
    base, avisos = limpiar(tablas)
    ediciones, siguiente = [], None
    for dia, corte in sorted(base["cortes"].items(), key=lambda c: c[1]["corte"], reverse=True):
        edicion = {"dia_id": dia, **corte,
                   **{p: calcular_periodo(base, corte["corte"], p, siguiente) for p in ("dia", "semana")}}
        siguiente = corte["corte"]
        edicion["informe"] = elegir_informe(base, corte["corte"])
        if edicion["dia"]["cantidad"]:
            ediciones.append(edicion)
        else:
            avisos.append(f"Cortes: el del {dia} no tiene notas en las 24 horas previas.")
    exigir(ediciones, "No hay ningún corte con notas verificadas.")

    ultima = ediciones[0]
    # Solo la pestaña Agenda necesita el mes. No multiplicar el histórico por treinta.
    ultima["mes"] = calcular_periodo(base, ultima["corte"], "mes")
    for tema in ultima["dia"]["temas"][:DESTACADOS + LISTADOS]:
        if not tema["resumen"]:
            avisos.append(f"Fichas: falta el resumen de «{tema['id']}» en el corte del {ultima['dia_id']}.")
    if not ultima["informe"] and any((f["tema"], f["hasta"]) == (INFORME, ultima["corte"]) for f in base["fichas"]):
        avisos.append(f"Fichas: el informe del corte del {ultima['dia_id']} no tiene bajada o cita notas de otra ventana.")
    revision, faltante = desde_tabla(tablas.get("Menciones"))
    avisos.extend(faltante)
    return {"ediciones": ediciones, "temas": historia(base, ultima),
            "medios": [m for m in base["medios"].values() if m["activo"]],
            "revision": revision, "redes": tablas.get("Redes"), "avisos": avisos}


def historia(base, ultima):
    """Reúne en una sola página todo lo registrado sobre cada tema."""
    paginas = {}
    for clave, tema in base["temas"].items():
        notas = sorted((n for n in base["notas"] if n["tema"] == clave and n["fecha"] < ultima["corte"]),
                       key=lambda n: n["fecha"], reverse=True)
        if notas:
            paginas[clave] = {
                **tema, "notas": notas, "medios": len({n["medio"] for n in notas}),
                "resumen": elegir_resumen(base["fichas"], clave, "dia", ultima["corte"], notas),
            }
    return paginas
