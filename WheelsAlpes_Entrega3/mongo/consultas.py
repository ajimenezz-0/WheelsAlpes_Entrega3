"""
Consultas RFC1-RFC3 y RFA1-RFA2 (pipelines de agregacion).

- Ejecuta cada pipeline contra Atlas y guarda el resultado en mongo/resultados/<rf>.json
- Genera mongo/consultas/<rf>.js con el MISMO pipeline en sintaxis mongosh (para la entrega).

Uso: python consultas.py
"""
import json, pathlib, datetime as dt
from bson import json_util
from conexion import get_db

BASE = pathlib.Path(__file__).resolve().parent
D = dt.datetime


# ----------------------------------------------------------------------------- RFC1
def rfc1(desde, hasta, zona=None):
    """Top 10 conductores por calificacion promedio en un periodo (filtro opcional por zona de origen)."""
    match = {"fecha_creacion": {"$gte": desde, "$lt": hasta}, "estado": {"$ne": "eliminada"}}
    match_rec = [{"$eq": ["$conductor.documento", "$$doc"]}, {"$eq": ["$estado", "completado"]},
                 {"$gte": ["$fecha", desde]}, {"$lt": ["$fecha", hasta]}]
    if zona:
        match["zona_origen"] = zona
        match_rec.append({"$eq": ["$zona_origen", zona]})
    return "resenas", [
        {"$match": match},
        {"$group": {"_id": "$conductor.documento", "nombre": {"$first": "$conductor.nombre"},
                    "promedio": {"$avg": "$calificacion"}, "total_resenas": {"$sum": 1}}},
        {"$sort": {"promedio": -1, "total_resenas": -1}},
        {"$limit": 10},
        {"$lookup": {"from": "recorridos", "let": {"doc": "$_id"},
                     "pipeline": [{"$match": {"$expr": {"$and": match_rec}}}, {"$count": "n"}],
                     "as": "viajes"}},
        {"$project": {"_id": 0, "documento": "$_id", "nombre": 1,
                      "calificacion_promedio": {"$round": ["$promedio", 2]}, "total_resenas": 1,
                      "viajes_completados": {"$ifNull": [{"$first": "$viajes.n"}, 0]}}},
    ]


# ----------------------------------------------------------------------------- RFC2
def rfc2(conductor, anio):
    """Evolucion mensual del promedio de un conductor en un anio."""
    return "resenas", [
        {"$match": {"conductor.documento": conductor, "estado": {"$ne": "eliminada"},
                    "fecha_creacion": {"$gte": D(anio, 1, 1), "$lt": D(anio + 1, 1, 1)}}},
        {"$group": {"_id": {"$month": "$fecha_creacion"}, "promedio": {"$avg": "$calificacion"},
                    "resenas": {"$sum": 1}}},
        {"$sort": {"_id": 1}},
        {"$setWindowFields": {"sortBy": {"_id": 1},
                              "output": {"promedio_anterior": {"$shift": {"output": "$promedio", "by": -1}}}}},
        {"$project": {"_id": 0, "mes": "$_id", "resenas": 1, "promedio": {"$round": ["$promedio", 2]},
                      "variacion": {"$round": [{"$subtract": ["$promedio", "$promedio_anterior"]}, 2]},
                      "tendencia": {"$switch": {"branches": [
                          {"case": {"$eq": ["$promedio_anterior", None]}, "then": "-"},
                          {"case": {"$gt": ["$promedio", {"$add": ["$promedio_anterior", 0.1]}]}, "then": "sube"},
                          {"case": {"$lt": ["$promedio", {"$subtract": ["$promedio_anterior", 0.1]}]}, "then": "baja"}],
                          "default": "estable"}}}},
    ]


# ----------------------------------------------------------------------------- RFC3
def rfc3(universidad):
    """Tabla comparativa de conductores activos de una universidad vs. el promedio de su zona."""
    return "perfiles", [
        {"$match": {"universidad": universidad, "roles": "conductor", "conductor.activo": True}},
        {"$lookup": {"from": "resenas", "localField": "_id", "foreignField": "conductor.documento",
                     "pipeline": [{"$match": {"estado": {"$ne": "eliminada"}}},
                                  {"$group": {"_id": None, "promedio": {"$avg": "$calificacion"},
                                              "total": {"$sum": 1},
                                              "respondidas": {"$sum": {"$cond": [{"$ifNull": ["$respuesta", False]}, 1, 0]}}}}],
                     "as": "r"}},
        {"$unwind": {"path": "$r", "preserveNullAndEmptyArrays": True}},
        {"$lookup": {"from": "resenas", "localField": "conductor.zona_principal", "foreignField": "zona_origen",
                     "pipeline": [{"$match": {"estado": {"$ne": "eliminada"}}},
                                  {"$group": {"_id": None, "promedio": {"$avg": "$calificacion"}}}],
                     "as": "z"}},
        {"$project": {"_id": 0, "documento": "$_id", "nombre": {"$concat": ["$nombre", " ", "$apellido"]},
                      "zona": "$conductor.zona_principal",
                      "calificacion_promedio": {"$round": [{"$ifNull": ["$r.promedio", 0]}, 2]},
                      "total_resenas": {"$ifNull": ["$r.total", 0]},
                      "pct_respondidas": {"$cond": [{"$gt": [{"$ifNull": ["$r.total", 0]}, 0]},
                                                    {"$round": [{"$multiply": [{"$divide": ["$r.respondidas", "$r.total"]}, 100]}, 1]}, 0]},
                      "promedio_zonal": {"$round": [{"$first": "$z.promedio"}, 2]},
                      "debajo_promedio_zonal": {"$lt": [{"$ifNull": ["$r.promedio", 0]}, {"$first": "$z.promedio"}]}}},
        {"$sort": {"calificacion_promedio": -1}},
    ]


# ----------------------------------------------------------------------------- RFA1
def rfa1(conductor, desde, hasta):
    """Tablero de reputacion del conductor (indicadores + evolucion) en un rango de fechas."""
    return "resenas", [
        {"$match": {"conductor.documento": conductor, "fecha_creacion": {"$gte": desde, "$lt": hasta}}},
        {"$facet": {
            "indicadores": [
                {"$group": {"_id": None,
                            "promedio": {"$avg": {"$cond": [{"$ne": ["$estado", "eliminada"]}, "$calificacion", None]}},
                            "total_recibidas": {"$sum": 1},
                            "publicadas": {"$sum": {"$cond": [{"$ne": ["$estado", "eliminada"]}, 1, 0]}},
                            "respondidas": {"$sum": {"$cond": [{"$ifNull": ["$respuesta", False]}, 1, 0]}},
                            "eliminadas": {"$sum": {"$cond": [{"$eq": ["$estado", "eliminada"]}, 1, 0]}},
                            "destacadas": {"$sum": {"$cond": [{"$eq": ["$estado", "destacada"]}, 1, 0]}}}},
                {"$project": {"_id": 0, "calificacion_promedio": {"$round": ["$promedio", 2]}, "total_recibidas": 1,
                              "eliminadas": 1, "destacadas": 1,
                              "pct_respondidas": {"$round": [{"$multiply": [{"$divide": ["$respondidas", "$total_recibidas"]}, 100]}, 1]}}}],
            "evolucion": [
                {"$match": {"estado": {"$ne": "eliminada"}}},
                {"$group": {"_id": {"$dateToString": {"format": "%Y-%m", "date": "$fecha_creacion"}},
                            "promedio": {"$avg": "$calificacion"}, "resenas": {"$sum": 1}}},
                {"$sort": {"_id": 1}},
                {"$project": {"_id": 0, "mes": "$_id", "resenas": 1, "promedio": {"$round": ["$promedio", 2]}}}],
            "distribucion_estrellas": [
                {"$match": {"estado": {"$ne": "eliminada"}}},
                {"$group": {"_id": "$calificacion", "cantidad": {"$sum": 1}}}, {"$sort": {"_id": -1}}],
        }},
    ]


# ----------------------------------------------------------------------------- RFA2
def rfa2(pasajero, desde, hasta):
    """Tablero de reputacion del pasajero: lo que escribio (resenas) y lo que recibio (calificaciones)."""
    rango = {"$gte": desde, "$lt": hasta}
    return "resenas", [
        {"$match": {"pasajero.documento": pasajero, "fecha_creacion": rango}},
        {"$project": {"tipo": "escrita", "calificacion": 1, "estado": 1,
                      "con_respuesta": {"$cond": [{"$ifNull": ["$respuesta", False]}, 1, 0]}}},
        {"$unionWith": {"coll": "calificaciones_pasajero", "pipeline": [
            {"$match": {"pasajero.documento": pasajero, "fecha_creacion": rango}},
            {"$project": {"tipo": "recibida", "calificacion": 1}}]}},
        {"$group": {"_id": None,
                    "resenas_escritas": {"$sum": {"$cond": [{"$and": [{"$eq": ["$tipo", "escrita"]}, {"$ne": ["$estado", "eliminada"]}]}, 1, 0]}},
                    "promedio_otorgado": {"$avg": {"$cond": [{"$and": [{"$eq": ["$tipo", "escrita"]}, {"$ne": ["$estado", "eliminada"]}]}, "$calificacion", None]}},
                    "resenas_con_respuesta": {"$sum": {"$cond": [{"$eq": ["$tipo", "escrita"]}, "$con_respuesta", 0]}},
                    "calificaciones_recibidas": {"$sum": {"$cond": [{"$eq": ["$tipo", "recibida"]}, 1, 0]}},
                    "promedio_recibido": {"$avg": {"$cond": [{"$eq": ["$tipo", "recibida"]}, "$calificacion", None]}}}},
        {"$project": {"_id": 0, "resenas_escritas": 1, "resenas_con_respuesta": 1, "calificaciones_recibidas": 1,
                      "promedio_otorgado": {"$round": ["$promedio_otorgado", 2]},
                      "promedio_recibido": {"$round": ["$promedio_recibido", 2]}}},
    ]


# ----------------------------------------------------------------------------- utilidades
def to_js(o, ind=0, ints=False):
    sp, sp2 = "  " * ind, "  " * (ind + 1)
    if isinstance(o, dt.datetime):
        return f'ISODate("{o:%Y-%m-%dT%H:%M:%SZ}")'
    if isinstance(o, dict):
        if not o:
            return "{}"
        items = [f"{sp2}{json.dumps(k) if not k.isidentifier() else k}: {to_js(v, ind + 1, ints)}" for k, v in o.items()]
        one = "{ " + ", ".join(i.strip() for i in items) + " }"
        return one if len(one) < 90 else "{\n" + ",\n".join(items) + "\n" + sp + "}"
    if isinstance(o, list):
        items = [to_js(v, ind + 1, ints) for v in o]
        one = "[" + ", ".join(items) + "]"
        return one if len(one) < 90 and "\n" not in one else "[\n" + ",\n".join(sp2 + i for i in items) + "\n" + sp + "]"
    if o is None:
        return "null"
    if type(o).__name__ == "ObjectId":
        return f'ObjectId("{o}")'
    if ints and isinstance(o, int) and not isinstance(o, bool):
        return f"NumberInt({o})"
    return json.dumps(o, ensure_ascii=False)


CASOS = [
    ("RFC1", "Top 10 conductores 2026 (todas las zonas)", rfc1, dict(desde=D(2026, 1, 1), hasta=D(2026, 12, 1))),
    ("RFC1_zona", "Top 10 conductores 2026, zona de origen Chapinero", rfc1,
     dict(desde=D(2026, 1, 1), hasta=D(2026, 12, 1), zona="Chapinero")),
    ("RFC2", "Evolucion mensual 2026 del conductor 1000000003", rfc2, dict(conductor="1000000003", anio=2026)),
    ("RFC3", "Conductores activos de la Universidad de los Andes", rfc3, dict(universidad="Universidad de los Andes")),
    ("RFA1", "Tablero conductor 1000000003 (2025-2026)", rfa1,
     dict(conductor="1000000003", desde=D(2025, 1, 1), hasta=D(2026, 12, 1))),
    ("RFA2", "Tablero pasajero 2000000001 (2025-2026)", rfa2,
     dict(pasajero="2000000001", desde=D(2025, 1, 1), hasta=D(2026, 12, 1))),
]


def main():
    db = get_db()
    (BASE / "consultas").mkdir(exist_ok=True); (BASE / "resultados").mkdir(exist_ok=True)
    for clave, titulo, fn, params in CASOS:
        col, pipeline = fn(**params)
        res = list(db[col].aggregate(pipeline))
        (BASE / "resultados" / f"{clave}.json").write_text(
            json_util.dumps(res, json_options=json_util.RELAXED_JSON_OPTIONS, ensure_ascii=False, indent=2),
            encoding="utf-8")
        cab = (f"// {clave} - {titulo}\n// {fn.__doc__.strip()}\n// Parametros: "
               + ", ".join(f"{k}={v:%Y-%m-%d}" if isinstance(v, dt.datetime) else f"{k}={v}" for k, v in params.items())
               + "\n// Ejecutar: mongosh \"<MONGO_URI>proyecto\" --file " + f"{clave}.js\n\n")
        (BASE / "consultas" / f"{clave}.js").write_text(
            cab + f"db = db.getSiblingDB('proyecto');\nprintjson(db.{col}.aggregate({to_js(pipeline)}).toArray());\n",
            encoding="utf-8")
        print(f"\n===== {clave}: {titulo} ({len(res)} docs)")
        print(json_util.dumps(res, json_options=json_util.RELAXED_JSON_OPTIONS, ensure_ascii=False)[:1500])


if __name__ == "__main__":
    main()
