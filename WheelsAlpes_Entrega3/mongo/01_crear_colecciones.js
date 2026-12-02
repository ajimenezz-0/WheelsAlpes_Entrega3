// =====================================================================
// Wheels Alpes - Entrega 3 (NoSQL)
// 01_crear_colecciones.js : crea la BD "proyecto", sus colecciones con
// esquema de validacion ($jsonSchema) e indices.
//
// Uso (desde la carpeta mongo/):
//   mongosh "<MONGO_URI>" --file 01_crear_colecciones.js
// =====================================================================
const fs = require('fs');
const path = require('path');
const base = typeof __dirname !== 'undefined' ? __dirname : '.';

db = db.getSiblingDB('proyecto');

const colecciones = ['perfiles', 'recorridos', 'resenas', 'calificaciones_pasajero'];
const indices = JSON.parse(fs.readFileSync(path.join(base, 'indices.json'), 'utf8'));

colecciones.forEach(nombre => {
  const validator = JSON.parse(
    fs.readFileSync(path.join(base, 'esquemas', nombre + '.json'), 'utf8'));
  const existe = db.getCollectionNames().includes(nombre);
  if (existe) {
    db.runCommand({ collMod: nombre, validator, validationLevel: 'strict', validationAction: 'error' });
    print('collMod      -> ' + nombre);
  } else {
    db.createCollection(nombre, { validator, validationLevel: 'strict', validationAction: 'error' });
    print('createCollection -> ' + nombre);
  }
  (indices[nombre] || []).forEach(ix => {
    const opts = { name: ix.name };
    if (ix.unique) opts.unique = true;
    db.getCollection(nombre).createIndex(ix.key, opts);
    print('   indice ' + ix.name);
  });
});

printjson(db.getCollectionInfos({}, { nameOnly: false }).map(c => ({ nombre: c.name, validacion: c.options.validationAction })));
