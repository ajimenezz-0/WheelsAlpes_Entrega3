// RFA2 - Tablero pasajero 2000000001 (2025-2026)
// Tablero de reputacion del pasajero: lo que escribio (resenas) y lo que recibio (calificaciones).
// Parametros: pasajero=2000000001, desde=2025-01-01, hasta=2026-12-01
// Ejecutar: mongosh "<MONGO_URI>proyecto" --file RFA2.js

db = db.getSiblingDB('proyecto');
printjson(db.resenas.aggregate([
  {
    "$match": {
      "pasajero.documento": "2000000001",
      fecha_creacion: { "$gte": ISODate("2025-01-01T00:00:00Z"), "$lt": ISODate("2026-12-01T00:00:00Z") }
    }
  },
  {
    "$project": {
      tipo: "escrita",
      calificacion: 1,
      estado: 1,
      con_respuesta: { "$cond": [{ "$ifNull": ["$respuesta", false] }, 1, 0] }
    }
  },
  {
    "$unionWith": {
      coll: "calificaciones_pasajero",
      pipeline: [
        {
          "$match": {
            "pasajero.documento": "2000000001",
            fecha_creacion: { "$gte": ISODate("2025-01-01T00:00:00Z"), "$lt": ISODate("2026-12-01T00:00:00Z") }
          }
        },
        { "$project": { tipo: "recibida", calificacion: 1 } }
      ]
    }
  },
  {
    "$group": {
      _id: null,
      resenas_escritas: {
        "$sum": {
          "$cond": [
            { "$and": [{ "$eq": ["$tipo", "escrita"] }, { "$ne": ["$estado", "eliminada"] }] },
            1,
            0
          ]
        }
      },
      promedio_otorgado: {
        "$avg": {
          "$cond": [
            { "$and": [{ "$eq": ["$tipo", "escrita"] }, { "$ne": ["$estado", "eliminada"] }] },
            "$calificacion",
            null
          ]
        }
      },
      resenas_con_respuesta: { "$sum": { "$cond": [{ "$eq": ["$tipo", "escrita"] }, "$con_respuesta", 0] } },
      calificaciones_recibidas: { "$sum": { "$cond": [{ "$eq": ["$tipo", "recibida"] }, 1, 0] } },
      promedio_recibido: { "$avg": { "$cond": [{ "$eq": ["$tipo", "recibida"] }, "$calificacion", null] } }
    }
  },
  {
    "$project": {
      _id: 0,
      resenas_escritas: 1,
      resenas_con_respuesta: 1,
      calificaciones_recibidas: 1,
      promedio_otorgado: { "$round": ["$promedio_otorgado", 2] },
      promedio_recibido: { "$round": ["$promedio_recibido", 2] }
    }
  }
]).toArray());
