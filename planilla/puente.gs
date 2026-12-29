/**
 * Puente de solo lectura entre la planilla y la web.
 * Va en un proyecto propio de script.google.com, así la planilla queda intacta.
 * Entrega las cinco pestañas que usa la agenda, únicamente estas columnas,
 * y la revisión de menciones que los radares guardan en Drive.
 */
const PLANILLA = "PEGAR_ACA_EL_IDENTIFICADOR_DE_LA_PLANILLA";
// Carpeta con los archivos Actores_ (ChatGPT) y Control_ (Claude). Vacía, la web busca nombres solo en los títulos.
const CARPETA_MENCIONES = "PEGAR_ACA_EL_IDENTIFICADOR_DE_LA_CARPETA";
const DIAS_DE_MENCIONES = 20; // La web muestra hasta 15.

const COLUMNAS = {
  Medios: ["medio_id", "medio", "dominio", "activo", "sede_o_alcance"],
  Temas: ["tema_id", "tema", "area"],
  Notas: ["nota_id", "publicada", "medio_id", "titulo", "url", "tema_id", "lectura", "verificada", "estado", "cargada",
    "ubicacion"],
  Fichas: ["hasta", "horas", "tema_id", "resumen", "fuentes", "estado"],
  Cortes: ["hasta", "previstos", "revisados", "estado", "observacion"],
};

function doGet() {
  let salida;
  try {
    salida = leerPlanilla();
  } catch (error) {
    console.error(error);
    salida = { error: "No se pudo leer la planilla." };
  }
  return ContentService.createTextOutput(JSON.stringify(salida))
    .setMimeType(ContentService.MimeType.JSON);
}

function leerPlanilla() {
  const libro = SpreadsheetApp.openById(PLANILLA);
  const zona = libro.getSpreadsheetTimeZone();
  const salida = {};
  for (const [nombre, columnas] of Object.entries(COLUMNAS)) {
    const filas = libro.getSheetByName(nombre).getDataRange().getValues();
    const titulos = filas[0].map((t) => String(t).trim().toLowerCase());
    const presentes = columnas.filter((c) => titulos.includes(c));
    const posiciones = presentes.map((c) => titulos.indexOf(c));
    salida[nombre] = [presentes].concat(
      filas.slice(1)
        .filter((fila) => fila.some((celda) => celda !== ""))
        .map((fila) => posiciones.map((i) => celdaComoTexto(fila[i], zona)))
    );
  }
  salida.Menciones = leerMenciones();
  return salida;
}

/** Una fila por nota revisada, aunque no nombre a nadie. Si Drive falla, la agenda sale igual. */
function leerMenciones() {
  const tabla = [["nota_id", "titulo", "titular", "texto"]];
  if (!CARPETA_MENCIONES) return tabla;
  try {
    const revisiones = archivosDeMenciones().flatMap(leerArchivo);
    // Si dos cierres revisaron la misma nota, vale el más reciente.
    revisiones.sort((a, b) => (a.orden < b.orden ? -1 : a.orden > b.orden ? 1 : 0));
    const notas = new Map();
    for (const { filas } of revisiones) for (const fila of filas) notas.set(fila[0], fila);
    return tabla.concat([...notas.values()]);
  } catch (error) {
    console.error(error);
    return tabla;
  }
}

function archivosDeMenciones() {
  const desde = Date.now() - DIAS_DE_MENCIONES * 24 * 60 * 60 * 1000;
  const archivos = DriveApp.getFolderById(CARPETA_MENCIONES).getFiles();
  const lista = [];
  while (archivos.hasNext()) {
    const archivo = archivos.next();
    if (/^(Actores|Control)_.*\.json$/.test(archivo.getName()) && archivo.getLastUpdated().getTime() >= desde) {
      lista.push(archivo);
    }
  }
  return lista;
}

/** Guarda por seis horas lo que ya leyó, para que la web no espere a Drive en cada visita. */
function leerArchivo(archivo) {
  const memoria = CacheService.getScriptCache();
  const clave = "menciones-" + archivo.getId() + "-" + archivo.getLastUpdated().getTime();
  const guardado = memoria.get(clave);
  if (guardado) return JSON.parse(guardado);
  let revisiones = [];
  try {
    const datos = JSON.parse(archivo.getBlob().getDataAsString("UTF-8").replace(/^\uFEFF/, ""));
    revisiones = [].concat(datos).map(resumirRevision);
  } catch (error) {
    console.error("No se pudo leer " + archivo.getName() + ": " + error);
    return []; // Sin guardar: se reintenta en la próxima lectura.
  }
  const texto = JSON.stringify(revisiones);
  if (texto.length < 90000) memoria.put(clave, texto, 21600);
  return revisiones;
}

function resumirRevision(datos) {
  const orden = String(datos.cierre).slice(0, 16).replace("T", " ") + " r" + (datos.revision > 0 ? datos.revision : 1);
  // Control_ trae una entrada por nota. Actores_ separa las notas revisadas de las que nombran a alguien.
  if (Array.isArray(datos.revision)) {
    return { orden, filas: datos.revision.filter((n) => n.estado === "completa").map((n) => [
      n.nota_id, "",
      n.menciones.filter((m) => m.titular).map((m) => m.nombre).join("|"),
      n.menciones.filter((m) => !m.titular).map((m) => m.nombre).join("|"),
    ]) };
  }
  const registros = new Map((datos.registros || []).filter((r) => r.id).map((r) => [r.id, r]));
  return { orden, filas: datos.revisadas.map((id) => {
    const r = registros.get(id) || {};
    return [id, r.titulo || "", (r.titular || []).join("|"), (r.texto || []).join("|")];
  }) };
}

function celdaComoTexto(valor, zona) {
  if (!(valor instanceof Date)) return valor;
  // Medio segundo de margen: las hojas guardan las 10:00 como 9:59:59,999.
  return Utilities.formatDate(new Date(valor.getTime() + 500), zona, "yyyy-MM-dd HH:mm");
}

/** Ejecutala una vez desde el editor para dar el permiso y ver cuántas filas lee. */
function probar() {
  const datos = leerPlanilla();
  for (const nombre in datos) console.log(nombre + ": " + (datos[nombre].length - 1) + " filas");
}
