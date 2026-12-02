// 03_pruebas_invalidas.js - Escenario de prueba 1 (RF1, RF2): todos deben fallar con
// 'Document failed validation' (code 121) o duplicate key (code 11000).
// Ejecutar: mongosh "<MONGO_URI>" --file 03_pruebas_invalidas.js
db = db.getSiblingDB('proyecto');
function intentar(desc, fn) {
  try { fn(); print('[FALLO PRUEBA] ' + desc + ': se acepto'); }
  catch (e) { print('[OK rechazado] ' + desc + ' -> code ' + e.code + ' ' + e.errmsg); }
}

intentar("RF1 - calificacion fuera de rango (6 estrellas)", () => db.resenas.insertOne({
    id_viaje: "V01500",
    conductor: {
      documento: "1000000003",
      nombre: "Mateo Rodríguez Silva",
      universidad: "Universidad de los Andes"
    },
    pasajero: { documento: "2000000099", nombre: "Prueba Pasajero" },
    zona_origen: "Suba",
    calificacion: NumberInt(6),
    comentario: "Buen viaje",
    fecha_creacion: ISODate("2026-11-20T15:00:00Z"),
    estado: "publicada",
    votos_utiles: NumberInt(0)
  }));

intentar("RF1 - calificacion 0", () => db.resenas.insertOne({
    id_viaje: "V01500",
    conductor: {
      documento: "1000000003",
      nombre: "Mateo Rodríguez Silva",
      universidad: "Universidad de los Andes"
    },
    pasajero: { documento: "2000000099", nombre: "Prueba Pasajero" },
    zona_origen: "Suba",
    calificacion: NumberInt(0),
    comentario: "Buen viaje",
    fecha_creacion: ISODate("2026-11-20T15:00:00Z"),
    estado: "publicada",
    votos_utiles: NumberInt(0)
  }));

intentar("RF1 - calificacion decimal (4.5)", () => db.resenas.insertOne({
    id_viaje: "V01500",
    conductor: {
      documento: "1000000003",
      nombre: "Mateo Rodríguez Silva",
      universidad: "Universidad de los Andes"
    },
    pasajero: { documento: "2000000099", nombre: "Prueba Pasajero" },
    zona_origen: "Suba",
    calificacion: 4.5,
    comentario: "Buen viaje",
    fecha_creacion: ISODate("2026-11-20T15:00:00Z"),
    estado: "publicada",
    votos_utiles: NumberInt(0)
  }));

intentar("RF1 - sin comentario (obligatorio)", () => db.resenas.insertOne({
    id_viaje: "V01500",
    conductor: {
      documento: "1000000003",
      nombre: "Mateo Rodríguez Silva",
      universidad: "Universidad de los Andes"
    },
    pasajero: { documento: "2000000099", nombre: "Prueba Pasajero" },
    zona_origen: "Suba",
    calificacion: NumberInt(4),
    fecha_creacion: ISODate("2026-11-20T15:00:00Z"),
    estado: "publicada",
    votos_utiles: NumberInt(0)
  }));

intentar("RF1 - comentario vacio", () => db.resenas.insertOne({
    id_viaje: "V01500",
    conductor: {
      documento: "1000000003",
      nombre: "Mateo Rodríguez Silva",
      universidad: "Universidad de los Andes"
    },
    pasajero: { documento: "2000000099", nombre: "Prueba Pasajero" },
    zona_origen: "Suba",
    calificacion: NumberInt(4),
    comentario: "",
    fecha_creacion: ISODate("2026-11-20T15:00:00Z"),
    estado: "publicada",
    votos_utiles: NumberInt(0)
  }));

intentar("RF1 - sin conductor", () => db.resenas.insertOne({
    id_viaje: "V01500",
    pasajero: { documento: "2000000099", nombre: "Prueba Pasajero" },
    zona_origen: "Suba",
    calificacion: NumberInt(4),
    comentario: "Buen viaje",
    fecha_creacion: ISODate("2026-11-20T15:00:00Z"),
    estado: "publicada",
    votos_utiles: NumberInt(0)
  }));

intentar("RF1 - estado no permitido", () => db.resenas.insertOne({
    id_viaje: "V01500",
    conductor: {
      documento: "1000000003",
      nombre: "Mateo Rodríguez Silva",
      universidad: "Universidad de los Andes"
    },
    pasajero: { documento: "2000000099", nombre: "Prueba Pasajero" },
    zona_origen: "Suba",
    calificacion: NumberInt(4),
    comentario: "Buen viaje",
    fecha_creacion: ISODate("2026-11-20T15:00:00Z"),
    estado: "pendiente",
    votos_utiles: NumberInt(0)
  }));

intentar("RF1 - estado eliminada sin marca de eliminacion", () => db.resenas.insertOne({
    id_viaje: "V01500",
    conductor: {
      documento: "1000000003",
      nombre: "Mateo Rodríguez Silva",
      universidad: "Universidad de los Andes"
    },
    pasajero: { documento: "2000000099", nombre: "Prueba Pasajero" },
    zona_origen: "Suba",
    calificacion: NumberInt(4),
    comentario: "Buen viaje",
    fecha_creacion: ISODate("2026-11-20T15:00:00Z"),
    estado: "eliminada",
    votos_utiles: NumberInt(0)
  }));

intentar("RF1 - fecha como texto", () => db.resenas.insertOne({
    id_viaje: "V01500",
    conductor: {
      documento: "1000000003",
      nombre: "Mateo Rodríguez Silva",
      universidad: "Universidad de los Andes"
    },
    pasajero: { documento: "2000000099", nombre: "Prueba Pasajero" },
    zona_origen: "Suba",
    calificacion: NumberInt(4),
    comentario: "Buen viaje",
    fecha_creacion: "2026-11-20",
    estado: "publicada",
    votos_utiles: NumberInt(0)
  }));

intentar("RF1 - campo no definido en el esquema", () => db.resenas.insertOne({
    id_viaje: "V01500",
    conductor: {
      documento: "1000000003",
      nombre: "Mateo Rodríguez Silva",
      universidad: "Universidad de los Andes"
    },
    pasajero: { documento: "2000000099", nombre: "Prueba Pasajero" },
    zona_origen: "Suba",
    calificacion: NumberInt(4),
    comentario: "Buen viaje",
    fecha_creacion: ISODate("2026-11-20T15:00:00Z"),
    estado: "publicada",
    votos_utiles: NumberInt(0),
    likes_pagados: NumberInt(100)
  }));

const existente = db.resenas.findOne({}, { _id: 0 });
intentar('RF1 - resena duplicada mismo viaje/pasajero', () => db.resenas.insertOne(existente));

const objetivo = db.resenas.findOne({ estado: 'publicada' });
intentar("RF2 - editar calificacion a 7", () => db.resenas.updateOne({ _id: objetivo._id }, { "$set": { calificacion: NumberInt(7) } }));
intentar("RF2 - editar comentario a vacio", () => db.resenas.updateOne({ _id: objetivo._id }, { "$set": { comentario: "" } }));
intentar("RF2 - editar calificacion como texto", () => db.resenas.updateOne({ _id: objetivo._id }, { "$set": { calificacion: "5" } }));
intentar("RF2 - borrar el comentario", () => db.resenas.updateOne({ _id: objetivo._id }, { "$unset": { comentario: "" } }));
