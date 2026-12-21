# Síntesis

**¿Cuándo se vuelve política una conversación?**

Un proyecto de Santiago Bonacci para seguir la agenda mediática de Córdoba. El informe más reciente abre la portada. Después aparecen los tres temas del día con más cobertura y la editorial más reciente.

Los informes y editoriales se editan en archivos de texto. La agenda se calcula por separado desde una planilla, con un ejemplo local para probar el sitio. Si la planilla falla, se conserva la lectura de las publicaciones y se avisa que la agenda no está disponible.

## Cargar un informe o una editorial

1. Duplicá el [informe de muestra](publicaciones/informes/trabajo.toml) o la [editorial de muestra](publicaciones/editoriales/parada.toml) en la misma carpeta. Usá un nombre corto, en minúscula, sin tildes ni espacios. Por ejemplo, `servicios-publicos.toml`.
2. Cambiá el título, la fecha, la bajada y el texto. Borrá la línea `muestra = true`, las fuentes del ejemplo y cualquier dato que no corresponda. Usá una línea en blanco entre párrafos. Cada subtítulo empieza con `## `.
3. Guardá el archivo en UTF-8 y volvé a cargar la página. El informe con la fecha más reciente pasa a la portada. El resto queda en el archivo. Al incorporar la primera pieza propia desaparecen las muestras de esa sección. Si dos piezas tienen la misma fecha, el nombre de archivo que quede último en orden alfabético aparece primero.

Ejemplo del formato de un archivo.

```toml
titulo = "Cómo se discute el transporte urbano"
fecha = 2026-12-21
autor = "Santiago Bonacci"
bajada = "Una lectura de las coberturas de la semana."

texto = """
Primer párrafo.

## Una pregunta para seguir

Otro párrafo.
"""
```

El campo `autor` es opcional. Para enlazar un informe ya subido, agregá `pdf = "https://example.org/informe.pdf"` antes de `texto` y reemplazá la dirección por la definitiva. Para citar noticias, agregá un bloque `[[fuentes]]` al final por cada fuente con su nombre y enlace, como en el ejemplo del repositorio.

La publicación se hace mediante archivos, sin panel de administración. El contenido del repositorio y los enlaces incluidos pueden quedar a la vista de terceros. Guardá los borradores y documentos reservados fuera del repositorio.

## Archivos para editar

| Elemento | Archivo |
| --- | --- |
| Identidad, navegación y portada | [templates/index.html](templates/index.html) |
| Colores, tamaños, móvil e impresión | [static/estilos.css](static/estilos.css) |
| Arte geométrico e ícono | [static/conversacion.webp](static/conversacion.webp) y [static/marca.svg](static/marca.svg) |
| Archivo de publicaciones y lectura | [templates/publicaciones.html](templates/publicaciones.html) y [lecturas.py](lecturas.py) |
| Ranking, períodos y temas de portada | [templates/agenda.html](templates/agenda.html) y [templates/ranking.html](templates/ranking.html) |
| Resúmenes y enlaces a las notas | [templates/fichas.html](templates/fichas.html) |
| Sobre Síntesis, medios y metodología | [templates/consultas.html](templates/consultas.html) |
| Navegación, impresión y cambio de corte | [static/agenda.js](static/agenda.js) |
| Datos de prueba y conteo | [datos/ejemplo.json](datos/ejemplo.json) y [agenda.py](agenda.py) |
| Lectura de la planilla y configuración | [hoja.py](hoja.py) y [app.py](app.py) |

Las tipografías se sirven desde [static/fonts](static/fonts) con sus licencias. La ilustración abstracta se generó con IA. La identidad usa azul noche, formas en azul y rojo, y detalles en amarillo cálido.

## Probar en Windows

Con Python 3.11 o posterior, abrí PowerShell en la carpeta del proyecto.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Abrí [la portada local](http://127.0.0.1:5000/). Usá Ctrl+C para detener el servidor. En macOS o Linux, creá el entorno con `python3 -m venv .venv` y usá `.venv/bin/python` en lugar del ejecutable de Windows.

La instalación arranca con una **edición de muestra del 19 de diciembre de 2026**. Es una selección acotada de notas públicas. Sus títulos son descriptivos y cada enlace dirige al medio original. Los recuentos se calculan al cargar la página.

## Cambiar la fuente de datos

Hay tres modos de lectura. El servidor elige en este orden.

1. **Google Sheets.** Configurá `SINTESIS_HOJA` con el identificador de la hoja, habilitá la API de Sheets y autorizá una identidad de Google con permiso de lectura sobre esa planilla. El servidor usa credenciales predeterminadas de Google. Si usás un archivo de credenciales, indicá su ruta en `GOOGLE_APPLICATION_CREDENTIALS` y mantenelo fuera del repositorio.
2. **Archivo local.** Si no definiste la variable anterior, `SINTESIS_ARCHIVO` puede apuntar a un JSON privado con las cinco pestañas como claves. Cada valor es una matriz de filas con los encabezados en la primera fila.
3. **Muestra.** Con las dos variables vacías se lee el archivo de ejemplo. Si la fuente configurada falla, aparece un aviso en el lugar de la agenda.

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

La portada resume hasta tres temas diarios. El ranking muestra hasta diez por período. Para revisar el resto de las notas, entrá a Medios.

La ruta `/radar` conserva el acceso directo al monitor. `/api/datos` devuelve los datos de la edición en JSON. Ambas rutas responden en modo lectura. Si instalás el sitio en internet, los datos mostrados serán accesibles a los visitantes con acceso al sitio. Mantené la planilla y los archivos de credenciales fuera del repositorio.

## Guardar una edición y comprobar cambios

```powershell
.\.venv\Scripts\python.exe exportar.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

El primer comando genera `dist/Sintesis_Cordoba.html`, una copia interactiva de la última edición disponible. Se puede abrir sin servidor. La copia queda fija en el corte utilizado. Para actualizarla ejecutá otra vez el comando. Solo se necesita internet para abrir enlaces externos. El segundo comando prueba conteos, fechas, duplicados, fichas, conexiones simuladas, rutas y exportación.
