// RFA1 - Tablero conductor 1000000003 (2025-2026)
// Tablero de reputacion del conductor (indicadores + evolucion) en un rango de fechas.
// Parametros: conductor=1000000003, desde=2025-01-01, hasta=2026-12-01
// Ejecutar: mongosh "<MONGO_URI>proyecto" --file RFA1.js

db = db.getSiblingDB('proyecto');
printjson(db.resenas.aggregate([
  {
    "$match": {
      "conductor.documento": "1000000003",
      fecha_creacion: { "$gte": ISODate("2025-01-01T00:00:00Z"), "$lt": ISODate("2026-12-01T00:00:00Z") }
    }
  },
  {
    "$facet": {
      indicadores: [
        {
          "$group": {
            _id: null,
            promedio: { "$avg": { "$cond": [{ "$ne": ["$estado", "eliminada"] }, "$calificacion", null] } },
            total_recibidas: { "$sum": 1 },
            publicadas: { "$sum": { "$cond": [{ "$ne": ["$estado", "eliminada"] }, 1, 0] } },
            respondidas: { "$sum": { "$cond": [{ "$ifNull": ["$respuesta", false] }, 1, 0] } },
            eliminadas: { "$sum": { "$cond": [{ "$eq": ["$estado", "eliminada"] }, 1, 0] } },
            destacadas: { "$sum": { "$cond": [{ "$eq": ["$estado", "destacada"] }, 1, 0] } }
          }
        },
        {
          "$project": {
            _id: 0,
            calificacion_promedio: { "$round": ["$promedio", 2] },
            total_recibidas: 1,
            eliminadas: 1,
            destacadas: 1,
            pct_respondidas: {
              "$round": [{ "$multiply": [{ "$divide": ["$respondidas", "$total_recibidas"] }, 100] }, 1]
            }
          }
        }
      ],
      evolucion: [
        { "$match": { estado: { "$ne": "eliminada" } } },
        {
          "$group": {
            _id: { "$dateToString": { format: "%Y-%m", date: "$fecha_creacion" } },
            promedio: { "$avg": "$calificacion" },
            resenas: { "$sum": 1 }
          }
        },
        { "$sort": { _id: 1 } },
        {
          "$project": { _id: 0, mes: "$_id", resenas: 1, promedio: { "$round": ["$promedio", 2] } }
        }
      ],
      distribucion_estrellas: [
        { "$match": { estado: { "$ne": "eliminada" } } },
        { "$group": { _id: "$calificacion", cantidad: { "$sum": 1 } } },
        { "$sort": { _id: -1 } }
      ]
    }
  }
]).toArray());
