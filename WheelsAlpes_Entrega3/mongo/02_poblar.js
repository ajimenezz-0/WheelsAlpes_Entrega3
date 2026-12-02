// =====================================================================
// 02_poblar.js - Carga los datos de prueba (mongo/datos/*.json, Extended JSON)
// generados por poblar.py a partir de los IDs reales de Oracle (DATOS.sql).
// Ejecutar desde la carpeta mongo/:  mongosh "<MONGO_URI>" --file 02_poblar.js
// Alternativa: mongoimport --uri "<MONGO_URI>proyecto" -c resenas --jsonArray datos/resenas.json
// =====================================================================
const fs = require('fs');
const path = require('path');
const base = typeof __dirname !== 'undefined' ? __dirname : '.';
db = db.getSiblingDB('proyecto');

['perfiles', 'recorridos', 'resenas', 'calificaciones_pasajero'].forEach(nombre => {
  const docs = EJSON.parse(fs.readFileSync(path.join(base, 'datos', nombre + '.json'), 'utf8'), { relaxed: false });
  db.getCollection(nombre).deleteMany({});
  const r = db.getCollection(nombre).insertMany(docs, { ordered: true });
  print(nombre.padEnd(25) + ' -> ' + Object.keys(r.insertedIds).length + ' documentos');
});
