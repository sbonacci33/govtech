/**
 * Puente de solo lectura entre la planilla y la web.
 * Va en un proyecto propio de script.google.com, así la planilla queda intacta.
 * Entrega las cinco pestañas que usa la agenda, únicamente estas columnas,
 * la revisión de menciones que los radares guardan en Drive y, si está configurado,
 * las lecturas publicables del radar de redes.
 */
// Estas propiedades se configuran solo en el proyecto privado de Apps Script.
const PROPIEDADES = PropertiesService.getScriptProperties();
const PLANILLA = PROPIEDADES.getProperty("PLANILLA");
const CARPETA_MENCIONES = PROPIEDADES.getProperty("CARPETA_MENCIONES");
// Opcional. Sin este dato, la web usa las copias de publicaciones/redes.
const PLANILLA_REDES = PROPIEDADES.getProperty("PLANILLA_REDES");
const DIAS_DE_MENCIONES = 20; // La web muestra hasta 15.

const COLUMNAS = {
  Medios: ["medio_id", "medio", "dominio", "activo", "sede_o_alcance"],
  Temas: ["tema_id", "tema", "area"],
  Notas: ["nota_id", "publicada", "medio_id", "titulo", "url", "tema_id", "lectura", "verificada", "estado", "cargada",
    "ubicacion"],
  Fichas: ["hasta", "horas", "tema_id", "resumen", "fuentes", "estado"],
  Cortes: ["hasta", "previstos", "revisados", "estado", "observacion"],
};
const LECTURAS = ["edicion", "desde", "hasta", "tipo", "orden", "titulo", "dirigente", "lectura", "publicaciones",
  "comentarios", "medios_o_cuentas", "enlaces", "estado"];

function respuesta_(objeto) {
  return ContentService.createTextOutput(JSON.stringify(objeto))
    .setMimeType(ContentService.MimeType.JSON);
}

function doGet() {
  return respuesta_({error: "Acceso denegado"});
}

function clave_() {
  const valor = PROPIEDADES.getProperty("SINTESIS_CLAVE") || "";
  return /^[a-f0-9]{64}$/.test(valor) ? valor : null;
}

// Solo GitHub o el cliente local envían la clave en el cuerpo HTTPS.
// La dirección abierta en un navegador no entrega tablas.
function doPost(e) {
  const esperada = clave_();
  let recibida;
  try {
    const cuerpo = e.postData.contents;
    if (cuerpo.length <= 256) recibida = JSON.parse(cuerpo).clave;
  } catch (_) {
    recibida = null;
  }
  if (!esperada || recibida !== esperada) return doGet();
  try {
    return respuesta_(leerPlanilla());
  } catch (_) {
    return respuesta_({error: "Lectura incompleta"});
  }
}

function leerPlanilla() {
  if (!PLANILLA || !CARPETA_MENCIONES) throw new Error("Faltan los identificadores privados.");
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
  // El texto operativo del equipo no sale de Google.
  const cortes = salida.Cortes;
  const pos = cortes[0].indexOf("observacion");
  if (pos >= 0) {
    cortes[0][pos] = "reconstruida";
    for (const fila of cortes.slice(1)) fila[pos] = /^reconstrucci[oó]n/i.test(String(fila[pos]).trim());
  }
  salida.Menciones = leerMenciones();
  if (salida.Menciones.length <= 1) throw new Error("Faltan las revisiones de menciones.");
  const redes = leerRedes();
  if (redes) salida.Redes = redes;
  return salida;
}

/** Solo lo publicable y la cobertura de cada edición. Si falla, la agenda se publica igual. */
function leerRedes() {
  if (!PLANILLA_REDES) return null;
  try {
    const libro = SpreadsheetApp.openById(PLANILLA_REDES);
    const zona = libro.getSpreadsheetTimeZone();
    const leer = (nombre) => {
      const [titulos, ...filas] = libro.getSheetByName(nombre).getDataRange().getValues();
      const claves = titulos.map((t) => String(t).trim().toLowerCase());
      return filas.map((fila) => Object.fromEntries(claves.map((c, i) => [c, celdaComoTexto(fila[i], zona)])));
    };
    const dia = (valor) => String(valor).slice(0, 10);
    const cobertura = new Map(leer("CONTROL").map((f) => [dia(f.fecha), String(f.estado).trim().toLowerCase()]));
    return [LECTURAS.concat("cobertura")].concat(
      leer("LECTURAS").filter((f) => String(f.estado).trim().toLowerCase() === "publicable")
        .map((f) => LECTURAS.map((c) => f[c]).concat(cobertura.get(dia(f.edicion)) || "")));
  } catch (error) {
    console.error(error);
    return null;
  }
}

/** Una fila por nota revisada, aunque no nombre a nadie. Una lectura vacía impide renovar el sitio. */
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
  if (!clave_()) throw new Error("Revisá SINTESIS_CLAVE en las propiedades del script.");
  const datos = leerPlanilla();
  for (const nombre in datos) console.log(nombre + ": " + (datos[nombre].length - 1) + " filas");
}
