// Pruebas locales sin permisos de Google. La copia en Apps Script se valida con probar().
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const secreto = crypto.randomBytes(32).toString("hex");
const props = { PLANILLA: "ejemplo", CARPETA_MENCIONES: "carpeta", SINTESIS_CLAVE: secreto };
let lecturas = 0;
const datos = {Cortes: [["hasta","observacion"], ["fecha", "Comentario interno"], ["otra", "Reconstrucción interna"]]};
const ctx = vm.createContext({
  console,
  PropertiesService: { getScriptProperties: () => ({getProperty: k => props[k]}) },
  ContentService: {MimeType:{JSON:"json"},createTextOutput: str=>({setMimeType:()=>JSON.parse(str)})},
  SpreadsheetApp:{openById: () => {
    lecturas++;
    return {getSpreadsheetTimeZone:()=> "America/Argentina/Cordoba",
      getSheetByName: nombre => ({getDataRange:()=>({getValues:()=>datos[nombre] || [["ejemplo"]]})})};
  }},
});
vm.runInContext(fs.readFileSync("planilla/puente.gs", "utf8"), ctx);
const envio = clave => ctx.doPost({postData:{contents:JSON.stringify({clave})}});
assert.ok(ctx.doGet().error);
assert.ok(ctx.doPost({}).error);
assert.ok(envio("incorrecta").error);
props.SINTESIS_CLAVE = "";
assert.ok(envio("").error);
assert.equal(lecturas,0);
props.SINTESIS_CLAVE=secreto;
// Los dos formatos coinciden en una nota. Debe prevalecer el cierre reciente.
const registros = [
  {cierre:"2026-12-29T22:00:00-03:00", revision:[{estado:"completa",nota_id:"a",
      menciones:[{nombre:"persona1",titular:true}]}]},
  {cierre:"2026-12-30 10:00",revision:1,revisadas:["a","b"],registros:[
      {id:"a",titulo:"Nota",titular:[],texto:["persona2"]}]}
];
ctx.archivosDeMenciones=()=> registros.map((r,i)=>({
  getId:()=>String(i),
  getLastUpdated:()=>new Date(),
  getBlob:()=>({getDataAsString:()=>JSON.stringify(r)})
}));
ctx.CacheService={getScriptCache:()=>({get:()=>null,put:()=>{}})};
const tablas = envio(secreto);
assert.equal(lecturas,1);
assert.equal(tablas.Menciones.length,3);
assert.equal(tablas.Menciones[1][3],"persona2");
assert.equal(tablas.Menciones[1][2],"");
assert.equal(tablas.Menciones[2][0],"b");
assert.equal(Object.keys(tablas).length,6);
assert.equal(tablas.Cortes[0][1],"reconstruida");
assert.equal(tablas.Cortes[1][1],false);
assert.equal(tablas.Cortes[2][1],true);
assert.ok(!JSON.stringify(tablas).includes("intern"));
assert.ok(!JSON.stringify(tablas).includes(secreto));
// El radar de redes es opcional: entrega solo lo publicable y su falla no frena la agenda.
assert.ok(!tablas.Redes);
props.PLANILLA_REDES = "redes";
const otro = vm.createContext({...ctx});
vm.runInContext(fs.readFileSync("planilla/puente.gs", "utf8"), otro);
datos.LECTURAS = [["edicion","titulo","estado","interno"], ["2026-12-31","Sale","publicable","privado"],
  ["2026-12-31","Queda","en_seguimiento","privado"]];
datos.CONTROL = [["fecha","estado","limitaciones"], ["2026-12-31","Parcial","privado"]];
const redes = otro.leerRedes();
assert.equal(redes.length,2);
assert.equal(redes[1][redes[0].indexOf("titulo")],"Sale");
assert.equal(redes[1][redes[0].indexOf("cobertura")],"parcial");
assert.ok(!JSON.stringify(redes).includes("privado"));
delete datos.CONTROL; datos.LECTURAS = null;
ctx.leerMenciones=()=> [["nota_id","titulo","titular","texto"]];
assert.ok(envio(secreto).error);
console.log("Puente verificado con datos simulados.");
