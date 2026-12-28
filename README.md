# Síntesis

La agenda de los medios de Córdoba: qué temas reciben más cobertura, con un resumen de cada uno y enlaces a las noticias originales. Un proyecto de Santiago Bonacci.

## Cómo funciona

```
Relevamiento diario  →  Planilla de Google  →  Puente de lectura  →  GitHub arma el sitio  →  Web
  (ya existe)             (queda intacta)       (planilla/puente.gs)   (tres veces por día)
```

El sitio no usa IA ni servidor propio: lee la planilla, cuenta y publica páginas. Si un día falta la planilla o viene con errores, queda en línea la última versión buena.

## Activar la actualización automática

Se hace una sola vez. **El sitio queda público** desde el paso 3.

1. **Puente.** Entrá a [script.google.com](https://script.google.com) con la cuenta dueña de la planilla y creá un proyecto nuevo. Pegá el contenido de [planilla/puente.gs](planilla/puente.gs) y completá el identificador de la planilla (la parte de su dirección entre `/d/` y `/edit`). Ejecutá `probar` una vez para dar el permiso. Después elegí *Implementar → Nueva implementación → Aplicación web*, con *Ejecutar como: yo* y *Acceso: cualquier usuario*. Copiá la dirección que termina en `/exec`.
2. **Páginas.** En GitHub, *Settings → Pages → Source*, elegí **GitHub Actions**.
3. **Secreto.** En *Settings → Secrets and variables → Actions*, creá `SINTESIS_ENLACE` con la dirección del puente.
4. **Primera publicación.** En *Actions → Publicar Síntesis*, tocá **Run workflow**.

La dirección del puente permite leer las cinco pestañas a quien la tenga, así que va solo en el secreto o en el archivo `.env`. Si se filtra, archivá la implementación y creá otra.

Las actualizaciones están previstas para las 10:25, 13:25 y 22:35 de Córdoba, después de cada cierre. GitHub no garantiza el horario y puede demorarlas varias horas. Para actualizar en el momento, usá **Run workflow**. En la de las 22:35, GitHub avisa por correo si la edición tiene más de 36 horas o si una publicación tiene errores. GitHub pausa las tareas programadas de los repositorios públicos después de 60 días sin cambios. Se reactivan desde la pestaña *Actions*.

## Cargar un informe o una editorial

1. En GitHub, entrá a `publicaciones/informes` o `publicaciones/editoriales` y elegí *Add file → Create new file*. El nombre termina en `.toml` y forma la dirección de la página: `transporte-urbano.toml`.
2. Pegá este modelo y completalo.

```toml
titulo = "Cómo se discute el transporte urbano"
fecha = 2026-12-21
autor = "Santiago Bonacci"
bajada = "Una lectura de las coberturas de la semana."

texto = """
Primer párrafo, con **negrita** y [enlaces](https://example.org).

## Un subtítulo

- Un punto
- Otro punto

| Medio | Notas |
| --- | --- |
| Uno | 12 |
"""

[[fuentes]]
nombre = "Medio · Título de la nota"
url = "https://example.org/nota"
```

3. Guardá con *Commit changes* en `main`. El sitio se actualiza solo.

`autor`, `pdf` (un enlace `https://`, antes de `texto`) y `fuentes` son opcionales. El repositorio es público: guardá los borradores en otro lado. Los dos textos de muestra se ven únicamente con los datos de muestra. Para publicar uno, borrá su línea `muestra = true`.

## Qué espera de la planilla

| Pestaña | Contenido |
| --- | --- |
| Medios | Identificador, nombre, dominio, actividad y sede |
| Temas | Identificador estable, nombre y área |
| Notas | Fecha y hora, medio, enlace, título, tema, verificación, ubicación y hora de carga (las dos últimas son opcionales) |
| Fichas | Resumen por cierre y período (24 o 168 horas), con los identificadores de sus notas separados por `\|` |
| Cortes | Fecha y hora de cierre, medios previstos y revisados, estado y observación (opcional) |

- **Una fila con errores queda afuera** y el resto se publica. Los avisos aparecen en el resumen de cada tarea de *Actions* y no en el sitio. Como el repositorio es público, esos avisos también lo son: nombran la fila y el motivo.
- **Los resúmenes son opcionales.** Alcanza con los de 24 horas de los diez temas con más notas. La vista semanal usa el resumen más reciente cuyas fuentes estén a la vista. Un tema sin resumen muestra sus notas.
- **Conservá los identificadores** de temas y medios. Para dejar de seguir un medio, poné `no` en `activo`: sus notas anteriores se mantienen.
- **Puede haber más de un corte por día.** El de las 10 h usa la fecha como dirección, `/archivo/2026-12-23/`. Los demás suman la hora: `/archivo/2026-12-23-2200/`.

- **Una reconstrucción se marca en la observación del corte.** Si empieza con «Reconstrucción», los gráficos la muestran con un arco de contorno.

### Regla de conteo

Cada nota completa, verificada e incluida cuenta una vez, en un solo tema. La ventana de 24 horas o 7 días termina justo antes del cierre. Una edición queda fija con el corte siguiente: las notas con una hora de `cargada` igual o posterior a ese corte solo entran en las páginas de tema y en las ediciones posteriores que abarquen su fecha. Las notas sin ese dato se cuentan siempre. El orden es por cantidad de notas, después por cantidad de medios y por último por la nota más reciente.

### Territorio y evolución

`territorio.py` lee la columna `ubicacion` y asigna cada nota a la capital, al interior, o a toda la provincia y varias zonas. «Córdoba» sola va a este último grupo, porque puede ser la ciudad o la provincia.

`evolucion.py` compara las últimas 14 ediciones con la misma hora de cierre. Así cada una cuenta 24 horas distintas y ninguna nota se repite.

## Probar en la computadora

Con Python 3.11 o posterior, en PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Abrí <http://127.0.0.1:5000/>. Sin configuración muestra una edición de ejemplo. Para ver los datos reales sin publicar nada, creá un archivo `.env` (Git lo ignora) con una línea:

```
SINTESIS_ENLACE=https://script.google.com/macros/s/…/exec
```

También podés usar una copia de la planilla en un archivo JSON. Git ignora los `.json`, salvo el de ejemplo:

```
SINTESIS_ARCHIVO=datos/reales.json
```

Otros comandos:

```powershell
.\.venv\Scripts\python.exe exportar.py                         # guarda el sitio en dist/, se abre sin servidor
.\.venv\Scripts\python.exe -m unittest discover -s tests       # pruebas
```

## Qué archivo toca cada cosa

| Para cambiar | Archivo |
| --- | --- |
| Portada y ediciones anteriores | [templates/edicion.html](templates/edicion.html) |
| Menú y pie | [templates/base.html](templates/base.html) |
| Páginas de territorio y evolución | [templates/territorio.html](templates/territorio.html) y [templates/evolucion.html](templates/evolucion.html) |
| Gráficos y piezas que se repiten | [templates/_piezas.html](templates/_piezas.html) |
| Página de un tema | [templates/tema.html](templates/tema.html) |
| Texto «Sobre» y metodología | [templates/sobre.html](templates/sobre.html) |
| Colores, tamaños, celular e impresión | [static/estilos.css](static/estilos.css) |
| Reglas de conteo y cantidad de temas en la portada | [agenda.py](agenda.py) |
| Reglas de territorio y de evolución | [territorio.py](territorio.py) y [evolucion.py](evolucion.py) |
| Lectura y limpieza de la planilla | [hoja.py](hoja.py) |
| Horarios de actualización | [.github/workflows/publicar.yml](.github/workflows/publicar.yml) |

## Diseño

La página toma la recova del Cabildo de Córdoba: cada arco es una edición y su altura es la cantidad de notas. El verde viene de las sierras, el rosa del lapacho en flor y el fondo de las paredes blanqueadas. Los colores principales evitan los que suelen asociarse con un partido. Se definen en las primeras líneas de [static/estilos.css](static/estilos.css).

Las tipografías son Archivo y Manuale, de la fundidora argentina Omnibus-Type. Se distribuyen con sus licencias en [static/fonts](static/fonts).
