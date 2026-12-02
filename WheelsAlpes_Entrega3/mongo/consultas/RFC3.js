// RFC3 - Conductores activos de la Universidad de los Andes
// Tabla comparativa de conductores activos de una universidad vs. el promedio de su zona.
// Parametros: universidad=Universidad de los Andes
// Ejecutar: mongosh "<MONGO_URI>proyecto" --file RFC3.js

db = db.getSiblingDB('proyecto');
printjson(db.perfiles.aggregate([
  {
    "$match": { universidad: "Universidad de los Andes", roles: "conductor", "conductor.activo": true }
  },
  {
    "$lookup": {
      from: "resenas",
      localField: "_id",
      foreignField: "conductor.documento",
      pipeline: [
        { "$match": { estado: { "$ne": "eliminada" } } },
        {
          "$group": {
            _id: null,
            promedio: { "$avg": "$calificacion" },
            total: { "$sum": 1 },
            respondidas: { "$sum": { "$cond": [{ "$ifNull": ["$respuesta", false] }, 1, 0] } }
          }
        }
      ],
      as: "r"
    }
  },
  { "$unwind": { path: "$r", preserveNullAndEmptyArrays: true } },
  {
    "$lookup": {
      from: "resenas",
      localField: "conductor.zona_principal",
      foreignField: "zona_origen",
      pipeline: [
        { "$match": { estado: { "$ne": "eliminada" } } },
        { "$group": { _id: null, promedio: { "$avg": "$calificacion" } } }
      ],
      as: "z"
    }
  },
  {
    "$project": {
      _id: 0,
      documento: "$_id",
      nombre: { "$concat": ["$nombre", " ", "$apellido"] },
      zona: "$conductor.zona_principal",
      calificacion_promedio: { "$round": [{ "$ifNull": ["$r.promedio", 0] }, 2] },
      total_resenas: { "$ifNull": ["$r.total", 0] },
      pct_respondidas: {
        "$cond": [
          { "$gt": [{ "$ifNull": ["$r.total", 0] }, 0] },
          { "$round": [{ "$multiply": [{ "$divide": ["$r.respondidas", "$r.total"] }, 100] }, 1] },
          0
        ]
      },
      promedio_zonal: { "$round": [{ "$first": "$z.promedio" }, 2] },
      debajo_promedio_zonal: { "$lt": [{ "$ifNull": ["$r.promedio", 0] }, { "$first": "$z.promedio" }] }
    }
  },
  { "$sort": { calificacion_promedio: -1 } }
]).toArray());
