# Síntesis

**Inteligencia y análisis político · Córdoba, Argentina**

¿Cuándo se vuelve política una conversación? La agenda de Síntesis permite seguir qué temas reciben más cobertura en los medios de Córdoba, comparar períodos y consultar las fuentes. Un proyecto de Santiago Bonacci.

## Cómo funciona

```
Relevamiento diario  →  Planilla de Google  →  Puente de lectura  →  GitHub arma el sitio  →  Web
  (ya existe)             (queda intacta)       (planilla/puente.gs)   (cuatro intentos por turno)
```

El sitio no llama a servicios de IA ni usa servidor propio. Las fichas de temas llegan de la planilla. El resumen de Hoy y los informes semanales tienen su propia edición en `publicaciones/`. El programa lee la planilla, cuenta y publica páginas. Si un día falta la planilla o viene con errores, queda en línea la última versión buena.

## Usar el radar en la computadora

Desde la raíz del proyecto, en PowerShell, con Python 3.11 o posterior:

```powershell
# Solo la primera vez, si todavía no tenés el entorno
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# Para iniciar la agenda
.\.venv\Scripts\python.exe app.py
```

Abrí <http://127.0.0.1:5000/>. Para actualizar el código desde otra computadora o asistente,
usá `git pull --ff-only origin main` y reiniciá Flask. Los archivos privados se configuran
en cada equipo. El código, las pruebas y la muestra se comparten por GitHub.

### Qué se ve al abrir la web

El menú tiene cinco secciones: Hoy, Agenda, Dirigentes, OPD e Informes.

**Hoy** muestra lo principal del último cierre: el resumen, los tres temas con más notas y acceso a los diez primeros y una entrada
a cada sección. Las noticias y las menciones usan la misma ventana de 24 horas. OPD indica sus propias fechas.
Al pie figuran la hora de cierre y los medios revisados. Los ejemplos se identifican como tales.

**Informes** separa los que arma Síntesis (la semana, los últimos siete días y el resumen de cada día)
de los que firma Santiago. Estos van en `publicaciones/informes` o `publicaciones/editoriales`.

**Agenda** tiene vistas de 24 horas, 7 días y 30 días. Dentro de Agenda, **Capital e interior** compara 3, 7 y 30 días.
Cada ventana cuenta las notas originales una vez. El archivo de cierres y los gráficos históricos también están ahí.

Si la página se ve distinta después de actualizar, detené Flask con Ctrl+C y verificá
la carpeta con `git rev-parse --show-toplevel` y la versión con `git log -1 --oneline`.
Reiniciá desde esa carpeta y entrá en la raíz de la web, sin `#agenda` ni `/archivo/`.
En local, Flask vuelve a leer los cambios de plantillas al recargar. Los cambios en
Python requieren reiniciar la aplicación.

### Conectar los radares (recomendado)

Una aplicación de Google entrega cinco tablas de Agenda y una de Menciones. Solo el proceso de generación conoce la clave. No la envíes en la URL ni la incluyas en código, archivos, capturas o conversaciones.

1. En [Apps Script](https://script.google.com) usá un proyecto privado de la cuenta propietaria sin otros editores. Pegá el contenido actualizado de [planilla/puente.gs](planilla/puente.gs).
2. En Configuración del proyecto, Propiedades de la secuencia de comandos, definí `PLANILLA` y `CARPETA_MENCIONES` con los dos identificadores correspondientes. Agregá `SINTESIS_CLAVE` con 64 caracteres hexadecimales aleatorios en minúscula generados en privado.
3. Ejecutá `probar`. Revisá los permisos de Google y comprobá las seis tablas, con filas en Menciones. La prueba no crea un enlace web.
4. Solo si decidís habilitar este servicio, desplegá como aplicación web que se ejecuta como propietario y recibe pedidos de cualquier usuario. La dirección de la aplicación es pública y consume cuota. El código exige la clave en el cuerpo de cada POST antes de leer Sheets o Drive. Archivá los despliegues previos sin protección. Abrí la dirección terminada en `/exec` en una ventana privada y comprobá que deniegue la lectura.
5. Para pruebas locales del puente, definí `SINTESIS_ENLACE` y `SINTESIS_CLAVE` solo en el entorno del proceso. `SINTESIS_PLANILLA` tiene prioridad en la vista local. Reiniciá Flask si cambia la fuente. Para Pages usá los secretos de Actions.

### Ver un corte sin configurar Google

Guardá la copia privada del radar en `datos/agenda.json` y volvé a iniciar `app.py`.
Es un JSON con las cinco pestañas en el formato del puente, cada una con su fila de
encabezados. La salida `/datos.json` contiene solo el cierre, la cobertura y los totales y no sirve como entrada.
La portada indica **Copia local**. Para actualizarla, reemplazá el archivo por una copia nueva.
Git ignora este archivo. Conservá `datos/ejemplo.json` tal como está.

### Leer la planilla privada desde Google Sheets

Esta opción usa la cuenta autorizada en tu computadora. No requiere publicar la hoja,
implementar otro puente ni modificar la automatización. Si ya tenés un puente de lectura
anterior, actualizalo antes de usarlo con la nueva clave.

1. Instalá el complemento en el mismo entorno de Flask con
   `.\.venv\Scripts\python.exe -m pip install "google-auth[requests]>=2.30,<3"`.
2. Usá un proyecto de Google Cloud con la API de Google Sheets habilitada. Configurá las
   [credenciales de aplicación locales de Google](https://docs.cloud.google.com/docs/authentication/set-up-adc-local-dev-environment)
   para una cuenta que ya pueda leer la hoja. El permiso necesario es
   `https://www.googleapis.com/auth/spreadsheets.readonly`. Si ya disponés de esa autorización,
   conservala. Para iniciar sesión con Google Cloud CLI y un cliente OAuth de escritorio propio,
   ejecutá el siguiente comando con la ruta de tu cliente **fuera del repositorio**.
   Este comando reemplaza las credenciales predeterminadas generadas previamente con la misma herramienta.

   ```powershell
   gcloud auth application-default login --client-id-file="RUTA_AL_CLIENTE_DE_ESCRITORIO" --scopes="https://www.googleapis.com/auth/spreadsheets.readonly"
   ```

3. En el archivo privado `.env`, junto a `app.py`, agregá `SINTESIS_PLANILLA=ID_DE_LA_PLANILLA`.
   Reemplazá el ejemplo por la parte entre `/d/` y `/edit` de tu planilla. También se acepta la URL
   de edición. No pegues claves ni tokens en el código, la terminal o el chat.
4. Reiniciá `app.py`. Comprobá que debajo de las cifras de la agenda figure **Google Sheets** y que coincidan
   la fecha y la hora con el último corte válido. El sitio lee las cinco pestañas en una
   [consulta de solo lectura](https://developers.google.com/workspace/sheets/api/reference/rest/v4/spreadsheets.values/batchGet).
   No escribe en la planilla ni abre una sesión de ChatGPT.

### Cómo saber qué datos estás viendo

Al iniciar `app.py` se elige la primera fuente disponible en este orden:

| Configuración | Origen en la portada |
| --- | --- |
| `SINTESIS_PLANILLA` | Google Sheets |
| `SINTESIS_ENLACE` y `SINTESIS_CLAVE` | Puente de lectura protegido |
| `SINTESIS_ARCHIVO` | Archivo local indicado, por ejemplo `datos/reales.json` |
| `datos/agenda.json` | Copia local |
| Sin configuración ni copia | Edición de muestra |

Al cambiar una variable o agregar la copia por primera vez, reiniciá la aplicación.
Una visita después de cinco minutos vuelve a leer la fuente elegida. Si falla, se muestra
un aviso y se conserva la última lectura válida en memoria. Si todavía no hubo una lectura
válida, aparece un error. Se reintenta al volver a consultar después de un minuto.
Para regresar a la copia local, quitá las variables que tengan prioridad y reiniciá.

Cinco temas se muestran con su resumen y otros cinco, plegados. «¿De qué se habló?» reúne todos los
temas de la vista por asunto. Los grupos de áreas están en `ASUNTOS`, en `agenda.py`.

### Pruebas y exportación

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe exportar.py
```

Las pruebas usan datos de ejemplo y no requieren cuenta de Google. La exportación a `dist/`
mantiene la configuración anterior. Solo usa el puente o el archivo indicado explícitamente
con `SINTESIS_ARCHIVO`. Si ambos faltan, exporta la muestra. La lectura directa de Sheets y la
detección automática de `datos/agenda.json` están reservadas a `app.py`. Mantené las copias,
los archivos de autorización y cualquier exportación privada fuera de Git.

## Publicación opcional en GitHub Pages

Hasta que habilites la variable de publicación, los ensayos manuales no suben páginas ni artefactos.

1. Integrá los cambios y comprobá las pruebas sobre main. Configurá el [puente protegido](#conectar-los-radares-recomendado) y verificá que abrir su enlace no devuelva tablas.
2. En Settings → Secrets and variables → Actions, creá los secretos de repositorio `SINTESIS_ENLACE` y `SINTESIS_CLAVE`. No uses variables públicas para estos valores.
3. En Actions → Publicar Síntesis → Run workflow elegí main y dejá Publicar desmarcado. Deben pasar probar y ensayo. La generación exige las seis tablas, revisiones de la semana y una edición válida de hasta 14 horas de antigüedad. Los datos rechazados nunca se reemplazan por muestras en este flujo.
4. Al decidir publicar, seleccioná Settings → Pages → Source → GitHub Actions. En la pestaña Variables de Actions creá la variable de repositorio `SINTESIS_PUBLICAR` con valor `si`. Desde entonces los cambios en main y los horarios programados pueden publicar. Para lanzar de inmediato, ejecutá el flujo en main con Publicar marcado. Revisá la dirección del paso Publicar.
5. GitHub intenta renovar la web en estos horarios de Córdoba. El inicio puede demorarse.

| Cierre del radar | Primera lectura | Reintentos |
| --- | --- | --- |
| 10 h | 10:25 | 11:25, 12:25 y 13:25 |
| 22 h | 22:35 | 23:35, 00:35 y 01:35 |

Cada ejecución programada busca el cierre del turno en la planilla. Después de medianoche sigue esperando el de las 22 h del día anterior. Si todavía está abierto, conserva la edición publicada. Si la última edición tiene más de 14 horas, falla el control de antigüedad y se mantiene la última versión válida.

Para incluir correcciones y menciones que llegan más tarde, se compara el contenido público completo con la versión en línea (`version.txt`). Si coincide, se evita repetir el despliegue. Si no se puede verificar la versión, se publica la nueva generación validada. La publicación manual y los cambios en main no dependen de esta comparación. Los horarios de los radares se gestionan por separado.

GitHub también consulta la web pública y verifica que la versión, la portada y los totales coincidan con la edición validada. Si Pages tarda en actualizarse, espera y vuelve a comprobar. Si no logra confirmar la coincidencia, la ejecución queda marcada como fallida en Actions. Este control es posterior al despliegue y no lo revierte.

Después de 60 días sin actividad en un repositorio público, GitHub puede deshabilitar las ejecuciones programadas. Controlá periódicamente la fecha de la portada y Actions.
6. Para frenar futuras publicaciones, cambiá la variable a `no` y cancelá ejecuciones de publicación pendientes. Esto no retira la edición que ya está en línea.

**Publicar al terminar cada carga (opcional).** [planilla/aviso.gs](planilla/aviso.gs) es independiente de los horarios y solo funciona con la variable de publicación habilitada. Este aviso revisa cada diez minutos si hay un cierre o un informe del día nuevo y le pide a GitHub que publique. Va en el mismo proyecto que el puente. Creá en GitHub un token de acceso detallado, solo para este repositorio y solo con el permiso *Actions: Read and write*. Guardalo en *Configuración del proyecto → Propiedades de la secuencia de comandos* con el nombre `GITHUB_TOKEN` y ejecutá `activarAviso` una vez. Los tokens vencen: al renovarlo, reemplazá esa propiedad.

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

3. Guardá con *Commit changes* en `main`. El sitio se actualiza si la publicación está habilitada.

`autor`, `pdf` (un enlace `https://`, antes de `texto`) y `fuentes` son opcionales. El repositorio es público: guardá los borradores en otro lado. Los dos textos de muestra se ven únicamente con los datos de muestra. Para publicar uno, borrá su línea `muestra = true`.

## Qué espera de la planilla

| Pestaña | Contenido |
| --- | --- |
| Medios | Identificador, nombre, dominio, actividad y sede |
| Temas | Identificador estable, nombre y área |
| Notas | Fecha y hora, medio, enlace, título, tema, verificación, ubicación y hora de carga (las dos últimas son opcionales) |
| Fichas | Resumen por cierre y período (24 o 168 horas), con los identificadores de sus notas separados por `\|` |
| Cortes | Fecha y hora de cierre, medios previstos y revisados, estado y observación (opcional) |

- **Controles.** Las filas inválidas se excluyen. Un cierre inválido o sin notas impide publicar. Los avisos menores solo indican una cantidad en Actions. Las observaciones internas no se muestran en Pages.
- **Los resúmenes son opcionales.** Alcanza con los de 24 horas de los diez temas con más notas. La vista semanal usa el resumen más reciente cuyas fuentes estén a la vista. Un tema sin resumen muestra sus notas.
- **Conservá los identificadores** de temas y medios. Para dejar de seguir un medio, poné `no` en `activo`: sus notas anteriores se mantienen.
- **Puede haber más de un corte por día.** El de las 10 h usa la fecha como dirección, `/archivo/2026-12-23/`. Los demás suman la hora: `/archivo/2026-12-23-2200/`.

- **Una nota sin hora se declara.** Si el medio informa el día pero no la hora, `verificada` lleva `no` y `publicada`, solo la fecha. Si lleva `no` y una hora, la nota queda afuera con un aviso.
- **Una reconstrucción se marca en la observación del corte.** Si empieza con «Reconstrucción», los gráficos la muestran con una columna de contorno.

### Ediciones de Hoy e Informes

La tarea del radar de la mañana (10:05) usa los cortes verificados y las fuentes originales. Al finalizar agrega
solo el texto público a main. Cada alta dispara el flujo habitual de pruebas y publicación. Los horarios son de Córdoba.
No se guardan en el repositorio las planillas, el acceso a los radares ni las notas internas.

- Después del relevamiento de la mañana, el resumen de las últimas 24 horas va en `publicaciones/resumenes/AAAA-MM-DD.toml` con el día del
  cierre de las 10 h. Incluye `fecha` de publicación, `corte` con hora, `titulo`, `bajada`, `texto` (un párrafo por línea)
  y `fuentes` (lista de URL exactas de las notas de esa edición). Solo aparece en el cierre al que pertenece.
  Si falta o alguna fuente no corresponde, se usa la ficha válida o las síntesis temáticas de la nueva ventana.
- Los domingos a la mañana, el informe se agrega a `publicaciones/informes/semana-AAAA-MM-DD.toml` con la fecha
  de publicación. Usa el formato de informes, `serie = "semanal"`, `corte` del sábado a las 22 h y fuentes públicas.
  El cuerpo lleva subtítulos Markdown y los enlaces van en `[[fuentes]]`. La entrega inicial del 31/12/2026
  es excepcional y usa el cierre del miércoles 30. Cada edición conserva su URL. El recuento móvil de
  `/informe-semanal/` se calcula aparte.
- Antes de crear una edición, revisar si ya existe. No sobrescribir una edición anterior. Comprobar el resultado
  de Pages y la fecha visible. No duplicar tareas de relevamiento, cortes ni fichas.

### Alternativa de resumen en la planilla

Si ya existe una fila revisada de Fichas, se puede aprovechar sin columnas ni hojas nuevas:

| hasta | horas | tema_id | resumen | fuentes | estado |
| --- | --- | --- | --- | --- | --- |
| el cierre de las 10 | 24 | `informe_diario` | título, bajada y párrafos, uno por renglón (Alt+Enter en la celda) | identificadores de las notas, separados por `\|` | revisada |

`informe_diario` no se agrega a Temas. Si la ficha es de un cierre previo del mismo día, se aclara la diferencia. Se publica solo si todas sus fuentes son notas de las
24 horas previas a su `hasta`. Si no cumple, queda un aviso y la portada abre con el tema
de más cobertura. Si hay más de una fila válida para el mismo cierre, vale la última.

### Regla de conteo

Cada nota completa, verificada e incluida cuenta una vez, en un solo tema. Cada ventana termina justo antes del cierre. Una edición queda fija con el corte siguiente: las notas con una hora de `cargada` igual o posterior a ese corte solo entran en las páginas de tema y en las ediciones posteriores que abarquen su fecha. Las notas sin ese dato se cuentan siempre. Una nota sin hora entra en una ventana solo si su día completo cae adentro: suma en las ventanas de 3 o más días, nunca en las 24 horas. El orden es por cantidad de notas, después por cantidad de medios y por último por la nota más reciente.

### Menciones políticas

La portada muestra cinco dirigentes y los empates de la quinta posición. En
`/dirigentes/` se pueden elegir 24 horas o 3, 7 y 15 días hasta el último cierre, con las notas
originales enlazadas. Una nota cuenta una vez por dirigente.

El puente entrega la revisión de título y texto que los radares guardan en Drive. Si dos
cierres revisaron la misma nota, vale el más reciente. En las notas sin revisar se buscan
nombres en el título registrado, que puede estar resumido: por eso puede haber más menciones
que las contadas. La página indica cuántas notas tienen el texto revisado.

En los títulos valen el nombre completo o el apellido inequívoco. «Juez» y «De la Sota»
exigen el nombre completo. La lista de diez personas y estas reglas están en `menciones.py`.
Las notas que los radares registran fuera de Agenda, por ejemplo las que no tienen hora,
no se cuentan.

Este criterio rige desde el 29/12/2026. Antes, con una sola nota revisada se contaban solo
las revisadas. Las cifras de los dos criterios no son comparables.

En Flask local se admite además una revisión propia en `instance/actores.json`, para las
notas que el puente no traiga. Ejemplo de formato:

```json
{"ejemplo": {"url": "https://example.org/nota", "titular": [], "texto": ["Luis Juez"]}}
```

### Redes: OPD y Dirigentes

`/opd/` (opinión pública digital) y `/dirigentes/` muestran las filas `publicable` de la hoja LECTURAS del radar de conversación digital: la síntesis, los pedidos y los cruces van en OPD; lo que publicó cada dirigente, en Dirigentes, junto a sus menciones en los medios. Las filas `en_seguimiento` no se publican. Nunca llegan nombres, usuarios ni textos literales de quienes comentan.

Hay dos caminos, y si una edición está en los dos vale la del puente:

- **Por el puente.** Agregá la propiedad `PLANILLA_REDES` en Apps Script, con el identificador de la planilla del radar digital, y publicá una versión nueva de [planilla/puente.gs](planilla/puente.gs). Si esa lectura falla, la agenda se publica igual.
- **Por archivo.** Una copia por edición en `publicaciones/redes/AAAA-MM-DD.json`: una lista de filas, con los encabezados de LECTURAS en la primera y una columna más, `cobertura`, con el estado de la hoja CONTROL.

Hoy y Dirigentes toman la última lectura cerrada hasta el corte de Agenda, con un máximo de ocho días de antigüedad. OPD conserva el archivo. Cada pedido requiere tres comentarios como mínimo y al menos dos publicaciones distintas con enlaces identificables. Las cantidades faltantes se distinguen del cero. Con la agenda de muestra no aparece ninguna lectura real.

### Territorio y evolución

`territorio.py` lee la columna `ubicacion` y asigna cada nota a la capital, al interior, o a toda la provincia y varias zonas. «Córdoba» sola va a este último grupo, porque puede ser la ciudad o la provincia. Los lugares de fuera de Córdoba no suman al interior.

`evolucion.py` compara hasta 14 ediciones con la misma hora de cierre dentro de cada etapa, separadas por el cambio del 29/12/2026 a las 22 h. Así cada una cuenta 24 horas distintas y ninguna nota se repite.

## Qué archivo toca cada cosa

| Para cambiar | Archivo |
| --- | --- |
| Tapa de la portada | [templates/_tapa.html](templates/_tapa.html) |
| Hoy | [templates/hoy.html](templates/hoy.html) |
| Temas y ediciones anteriores | [templates/edicion.html](templates/edicion.html) |
| Menú y pie | [templates/base.html](templates/base.html) |
| Páginas de territorio y evolución | [templates/territorio.html](templates/territorio.html) y [templates/evolucion.html](templates/evolucion.html) |
| Gráficos y piezas que se repiten | [templates/_piezas.html](templates/_piezas.html) |
| Página de un tema | [templates/tema.html](templates/tema.html) |
| Textos «Metodología» y «Sobre» | [templates/metodologia.html](templates/metodologia.html) y [templates/sobre.html](templates/sobre.html) |
| Colores, tamaños, celular e impresión | [static/estilos.css](static/estilos.css) |
| Reglas de conteo y cantidad de temas en la portada | [agenda.py](agenda.py) |
| Reglas de territorio y de evolución | [territorio.py](territorio.py) y [evolucion.py](evolucion.py) |
| Lectura y limpieza de la planilla | [hoja.py](hoja.py) |
| Menciones de dirigentes | [menciones.py](menciones.py) |
| OPD y dirigentes en redes | [redes.py](redes.py), [templates/opd.html](templates/opd.html) y [templates/dirigentes.html](templates/dirigentes.html) |
| Enlace con Google y aviso de cierre | [planilla/puente.gs](planilla/puente.gs) y [planilla/aviso.gs](planilla/aviso.gs) |
| Horarios de actualización | [.github/workflows/publicar.yml](.github/workflows/publicar.yml) |

## Diseño

La web dice algo y lo cierra: letra enorme, negro sobre blanco roto y un único punto rojo. El rojo se usa solo para ese punto.

Cada sección tiene un solo color, que aparece en su entrada, su imagen, su resaltador y el menú: Agenda, amarillo; Dirigentes, rosa; OPD, celeste; Informes, verde. En Hoy, cada bloque lleva el color de la sección a la que conduce. No se usan colores por asunto ni por párrafo.

Las imágenes están en [static/dibujos](static/dibujos). Son ilustraciones propias: modelos en 3D pasados por una trama de puntos, en blanco y negro y con fondo transparente. El color lo pone la sección. La tapa, el primer tema de Agenda y la página de cada tema eligen la suya según el asunto (`DIBUJOS` en [agenda.py](agenda.py)). La urna se reserva para Elecciones. No se copian fotos de los medios, porque tienen derechos. Para cambiar una o sumar otra, ver [ilustraciones/hacer.py](ilustraciones/hacer.py).

El resaltador marca lo esencial de los resúmenes y mide las cantidades en los listados. No va en los títulos. Ningún color identifica a un partido ni a un dirigente. Los colores se definen en las primeras líneas de [static/estilos.css](static/estilos.css).

Para elegir qué se resalta, encerrá la frase entre dos signos igual: `==así==`. Sirve en el resumen del día, las fichas de temas, las lecturas de redes, los informes y las editoriales. Si un resumen no tiene marcas, la web resalta su comienzo. En el cuerpo de un informe o una editorial solo se resalta lo marcado.

Los títulos del resumen del día lucen mejor con menos de 42 caracteres: en ese caso la portada usa la letra más grande.

La dirección de `estilos.css` cambia cuando cambia su contenido. Así el navegador siempre usa los estilos de la versión publicada.

La tipografía es Inter Tight. Se distribuye con su licencia en [static/fonts](static/fonts).

### Informes solo para la computadora

Con Flask local, los archivos TOML de confianza en `instance/informes/` y
`instance/editoriales/` se leen junto a las publicaciones públicas. Podés agregar
`tipo_local = "Ensayo"` y una ilustración WebP del mismo nombre junto al informe.
La portada destaca la pieza más reciente. La carpeta instance está ignorada por Git
y queda fuera de la exportación estática. Usá únicamente textos propios o revisados,
porque admiten HTML. Evitá subir archivos privados a publicaciones/.
