// RFC1 - Top 10 conductores 2026 (todas las zonas)
// Top 10 conductores por calificacion promedio en un periodo (filtro opcional por zona de origen).
// Parametros: desde=2026-01-01, hasta=2026-12-01
// Ejecutar: mongosh "<MONGO_URI>proyecto" --file RFC1.js

db = db.getSiblingDB('proyecto');
printjson(db.resenas.aggregate([
  {
    "$match": {
      fecha_creacion: { "$gte": ISODate("2026-01-01T00:00:00Z"), "$lt": ISODate("2026-12-01T00:00:00Z") },
      estado: { "$ne": "eliminada" }
    }
  },
  {
    "$group": {
      _id: "$conductor.documento",
      nombre: { "$first": "$conductor.nombre" },
      promedio: { "$avg": "$calificacion" },
      total_resenas: { "$sum": 1 }
    }
  },
  { "$sort": { promedio: -1, total_resenas: -1 } },
  { "$limit": 10 },
  {
    "$lookup": {
      from: "recorridos",
      let: { doc: "$_id" },
      pipeline: [
        {
          "$match": {
            "$expr": {
              "$and": [
                { "$eq": ["$conductor.documento", "$$doc"] },
                { "$eq": ["$estado", "completado"] },
                { "$gte": ["$fecha", ISODate("2026-01-01T00:00:00Z")] },
                { "$lt": ["$fecha", ISODate("2026-12-01T00:00:00Z")] }
              ]
            }
          }
        },
        { "$count": "n" }
      ],
      as: "viajes"
    }
  },
  {
    "$project": {
      _id: 0,
      documento: "$_id",
      nombre: 1,
      calificacion_promedio: { "$round": ["$promedio", 2] },
      total_resenas: 1,
      viajes_completados: { "$ifNull": [{ "$first": "$viajes.n" }, 0] }
    }
  }
]).toArray());
