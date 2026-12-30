/**
 * Opcional. Pide a GitHub que publique apenas termina una carga, sin esperar sus horarios.
 * Va en el mismo proyecto de script.google.com que puente.gs.
 *
 * Necesita la propiedad GITHUB_TOKEN en Configuración del proyecto → Propiedades de la secuencia de comandos:
 * un token de acceso detallado, solo para este repositorio y solo con el permiso Actions (lectura y escritura).
 * No lo pegues en el código.
 */
const REPOSITORIO = "sbonacci33/govtech";

/** Ejecutala una sola vez. Revisa cada diez minutos si hay un cierre nuevo. */
function activarAviso() {
  desactivarAviso();
  ScriptApp.newTrigger("avisarCierreNuevo").timeBased().everyMinutes(10).create();
}

function desactivarAviso() {
  ScriptApp.getProjectTriggers()
    .filter((t) => t.getHandlerFunction() === "avisarCierreNuevo")
    .forEach((t) => ScriptApp.deleteTrigger(t));
}

function avisarCierreNuevo() {
  const propiedades = PropertiesService.getScriptProperties();
  const estado = estadoDeLaCarga();
  if (estado === propiedades.getProperty("ULTIMO_AVISO")) return;
  const respuesta = UrlFetchApp.fetch(
    "https://api.github.com/repos/" + REPOSITORIO + "/actions/workflows/publicar.yml/dispatches", {
      method: "post",
      contentType: "application/json",
      headers: { Authorization: "Bearer " + propiedades.getProperty("GITHUB_TOKEN"), Accept: "application/vnd.github+json" },
      payload: JSON.stringify({ ref: "main", inputs: { publicar: "true" } }),
      muteHttpExceptions: true,
    });
  const codigo = respuesta.getResponseCode();
  // Sin guardar el estado, el próximo intento vuelve a pedirlo. Google avisa por correo si sigue fallando.
  if (codigo < 200 || codigo > 299) throw new Error("GitHub respondió " + codigo + ". Revisá GITHUB_TOKEN.");
  propiedades.setProperty("ULTIMO_AVISO", estado);
}

/** Cambia con cada cierre publicable, con cada informe del día y con cada archivo de menciones. */
function estadoDeLaCarga() {
  const libro = SpreadsheetApp.openById(PLANILLA);
  const [titulos, ...filas] = libro.getSheetByName("Cortes").getDataRange().getDisplayValues();
  const columna = (nombre) => titulos.map((t) => t.trim().toLowerCase()).indexOf(nombre);
  const cierres = filas.filter((f) => f[columna("hasta")] && f[columna("estado")].trim().toLowerCase() !== "abierto");
  const archivos = CARPETA_MENCIONES ? archivosDeMenciones() : [];
  const informes = libro.getSheetByName("Fichas").getDataRange().getDisplayValues()
    .filter((f) => f.includes("informe_diario")).length;
  const ultimo = Math.max(0, ...archivos.map((a) => a.getLastUpdated().getTime()));
  return cierres.length + "|" + (cierres.length ? cierres[cierres.length - 1][columna("hasta")] : "") + "|" + informes + "|" + ultimo;
}
