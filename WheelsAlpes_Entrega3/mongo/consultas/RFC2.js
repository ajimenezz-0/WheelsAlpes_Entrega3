// RFC2 - Evolucion mensual 2026 del conductor 1000000003
// Evolucion mensual del promedio de un conductor en un anio.
// Parametros: conductor=1000000003, anio=2026
// Ejecutar: mongosh "<MONGO_URI>proyecto" --file RFC2.js

db = db.getSiblingDB('proyecto');
printjson(db.resenas.aggregate([
  {
    "$match": {
      "conductor.documento": "1000000003",
      estado: { "$ne": "eliminada" },
      fecha_creacion: { "$gte": ISODate("2026-01-01T00:00:00Z"), "$lt": ISODate("2027-01-01T00:00:00Z") }
    }
  },
  {
    "$group": {
      _id: { "$month": "$fecha_creacion" },
      promedio: { "$avg": "$calificacion" },
      resenas: { "$sum": 1 }
    }
  },
  { "$sort": { _id: 1 } },
  {
    "$setWindowFields": {
      sortBy: { _id: 1 },
      output: { promedio_anterior: { "$shift": { output: "$promedio", by: -1 } } }
    }
  },
  {
    "$project": {
      _id: 0,
      mes: "$_id",
      resenas: 1,
      promedio: { "$round": ["$promedio", 2] },
      variacion: { "$round": [{ "$subtract": ["$promedio", "$promedio_anterior"] }, 2] },
      tendencia: {
        "$switch": {
          branches: [
            { case: { "$eq": ["$promedio_anterior", null] }, then: "-" },
            { case: { "$gt": ["$promedio", { "$add": ["$promedio_anterior", 0.1] }] }, then: "sube" },
            {
              case: { "$lt": ["$promedio", { "$subtract": ["$promedio_anterior", 0.1] }] },
              then: "baja"
            }
          ],
          default: "estable"
        }
      }
    }
  }
]).toArray());
