# Síntesis · Agenda mediática de Córdoba

Una página para comparar qué temas cubren los medios cordobeses en 24 horas y en siete días. Al elegir un tema se abre la síntesis con enlaces a las notas originales. En **Medios** se puede consultar el detalle de cada fuente. El botón **Imprimir** prepara la ficha seleccionada.

## Probar en Windows

Con Python 3.11 o posterior, abrí PowerShell en la carpeta del proyecto.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Abrí [la portada local](http://127.0.0.1:5000/). Usá Ctrl+C para detener el servidor. En macOS o Linux, creá el entorno con `python3 -m venv .venv` y usá `.venv/bin/python` en lugar del ejecutable de Windows.

La instalación arranca con una **edición de muestra del 19 de diciembre de 2026**. Es una selección acotada de notas públicas. Sus títulos son descriptivos y cada enlace dirige al medio original. Los recuentos se calculan al cargar la página.

## Dónde editar

| Para modificar | Abrí |
| --- | --- |
| Nombre, título, bajada, navegación y fecha | [templates/index.html](templates/index.html) |
| Orden visual, barras y botón para ver todos los temas | [templates/ranking.html](templates/ranking.html) |
| Ficha del tema, resumen y fuentes | [templates/fichas.html](templates/fichas.html) |
| Metodología y listado de medios | [templates/consultas.html](templates/consultas.html) |
| Colores, tipografías, tamaños y reglas para celular e impresión | [static/estilos.css](static/estilos.css) |
| Ilustración de Córdoba e ícono | [static/cordoba.svg](static/cordoba.svg) y [static/marca.svg](static/marca.svg) |
| Selección de períodos, temas y diálogos | [static/agenda.js](static/agenda.js) |
| Notas y resúmenes de la muestra | [datos/ejemplo.json](datos/ejemplo.json) |
| Cómputo, orden y validación de enlaces | [agenda.py](agenda.py) |
| Lectura y columnas de la planilla | [hoja.py](hoja.py) |
| Rutas, archivo y configuración | [app.py](app.py) |

Si querés probar otro título o color, cambiá el archivo, guardá y reiniciá el servidor. Los estilos y los scripts se editan directamente. Las fuentes tipográficas se sirven desde [static/fonts](static/fonts) con sus licencias.

## Cambiar la fuente de datos

Hay tres modos de lectura. El servidor elige en este orden.

1. **Google Sheets.** Configurá `SINTESIS_HOJA` con el identificador de la hoja, habilitá la API de Sheets y autorizá una identidad de Google con permiso de lectura sobre esa planilla. El servidor usa credenciales predeterminadas de Google. Si usás un archivo de credenciales, indicá su ruta en `GOOGLE_APPLICATION_CREDENTIALS` y mantenelo fuera del repositorio.
2. **Archivo local.** Si no definiste la variable anterior, `SINTESIS_ARCHIVO` puede apuntar a un JSON privado con las cinco pestañas como claves. Cada valor es una matriz de filas con los encabezados en la primera fila.
3. **Muestra.** Con las dos variables vacías se lee el archivo de ejemplo. Si falla una fuente configurada se muestra un aviso de error para evitar confusiones con la muestra.

La web consume una planilla que ya tiene notas y resúmenes. La recolección diaria se realiza por separado. El servidor lee las pestañas en una consulta de solo lectura y reutiliza la respuesta durante cinco minutos por proceso. Al recargar, muestra el último corte cerrado, parcial o piloto. Si hay más de uno, se puede elegir otro en la fecha.

| Pestaña | Contenido |
| --- | --- |
| Medios | Identificador, nombre, dominio, actividad y sede |
| Temas | Identificador estable, nombre y área |
| Notas | Publicación en hora de Córdoba, medio, enlace, título, tema y estado de verificación |
| Fichas | Resumen por cierre, período de 24 o 168 horas, tema e identificadores de las notas separados por `\|` |
| Cortes | Fecha y hora de cierre, medios previstos y revisados, estado |

Las columnas requeridas están al inicio de [hoja.py](hoja.py). Las fechas admiten el formato local `AAAA-MM-DD HH:MM` y el valor numérico de Sheets. Conservá los identificadores de temas y medios del archivo. Los recuentos históricos necesitan el mismo panel de medios que figura en cada corte.

## Regla de conteo

El período empieza a las 10 h y termina justo antes de las 10 h del cierre. Cada artículo tiene un único tema. Se incluyen textos completos, verificados y marcados como incluidos. Los duplicados y las referencias a otras fechas o temas invalidan la edición hasta que se corrijan. Primero se ordena por notas, después por medios distintos y luego por la publicación más reciente.

La ruta `/radar` conserva el acceso directo al monitor. `/api/datos` devuelve los datos de la edición en JSON. Ambas rutas responden en modo lectura. Si instalás el sitio en internet, los datos mostrados serán accesibles a los visitantes con acceso al sitio. Mantené la planilla y los archivos de credenciales fuera del repositorio.

## Guardar una edición y comprobar cambios

```powershell
.\.venv\Scripts\python.exe exportar.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

El primer comando genera `dist/Sintesis_Cordoba.html`, una copia interactiva de la última edición disponible. Se puede abrir sin servidor. Los enlaces a los medios requieren internet. El segundo comando prueba conteos, fechas, duplicados, fichas, conexiones simuladas, rutas y exportación.
