/**
 * Puente de solo lectura entre la planilla y la web.
 * Va en un proyecto propio de script.google.com, así la planilla queda intacta.
 * Entrega las cinco pestañas que usa la agenda y únicamente estas columnas.
 */
const PLANILLA = "PEGAR_ACA_EL_IDENTIFICADOR_DE_LA_PLANILLA";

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
  return salida;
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
