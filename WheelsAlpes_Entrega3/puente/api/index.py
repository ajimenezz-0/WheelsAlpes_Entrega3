"""
API puente APEX <-> MongoDB Atlas (Wheels Alpes, Entrega 3).

APEX (Oracle) no puede hablar el protocolo de MongoDB, asi que llama por HTTPS a esta API
con APEX_WEB_SERVICE. La API solo ejecuta operaciones permitidas sobre las colecciones del
proyecto; toda la logica de negocio (RF1-RF9, RFC, RFA) vive en el paquete PL/SQL PKG_RESENAS.

POST /api/mongo   (header x-api-key)
  {"op": "aggregate",  "coleccion": "resenas", "pipeline": [...]}
  {"op": "insertOne",  "coleccion": "resenas", "documento": {...}}
  {"op": "updateOne",  "coleccion": "resenas", "filtro": {...}, "update": {...} | [...]}
Los valores en Extended JSON ({"$date": ...}, {"$oid": ...}) se convierten a tipos BSON.
Respuesta: {"ok": true, "resultado": ...}  |  {"ok": false, "error": "...", "code": n}
Fechas -> "YYYY-MM-DDTHH:MM:SSZ", ObjectId -> string hexadecimal.
"""
import os, datetime as dt
from flask import Flask, request, Response
from bson import json_util, ObjectId
from pymongo import MongoClient
from pymongo.errors import PyMongoError, OperationFailure, DuplicateKeyError, WriteError

app = Flask(__name__)
COLECCIONES = {"perfiles", "recorridos", "resenas", "calificaciones_pasajero"}
PROHIBIDOS = {"$out", "$function", "$accumulator", "$where"}
_client = None


def db():
    global _client
    if _client is None:
        _client = MongoClient(os.environ["MONGO_URI"], serverSelectionTimeoutMS=10000)
    return _client[os.environ.get("MONGO_DB", "proyecto")]


def plano(o):
    if isinstance(o, dict):
        return {k: plano(v) for k, v in o.items()}
    if isinstance(o, list):
        return [plano(v) for v in o]
    if isinstance(o, ObjectId):
        return str(o)
    if isinstance(o, dt.datetime):
        return o.strftime("%Y-%m-%dT%H:%M:%SZ")
    return o


def oids(filtro):
    """Permite filtrar por _id enviando el hex como string."""
    if isinstance(filtro, dict) and isinstance(filtro.get("_id"), str) and ObjectId.is_valid(filtro["_id"]):
        filtro["_id"] = ObjectId(filtro["_id"])
    return filtro


def revisar(o):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in PROHIBIDOS:
                raise ValueError(f"operador no permitido: {k}")
            if k == "$merge" and (v.get("into") if isinstance(v, dict) else v) not in COLECCIONES:
                raise ValueError("$merge solo hacia colecciones del proyecto")
            revisar(v)
    elif isinstance(o, list):
        for v in o:
            revisar(v)


def respuesta(cuerpo, status=200):
    return Response(json_util.dumps(cuerpo, ensure_ascii=False), status=status,
                    mimetype="application/json; charset=utf-8")


@app.get("/api/ping")
def ping():
    db().client.admin.command("ping")
    return respuesta({"ok": True, "db": db().name})


@app.post("/api/mongo")
def mongo():
    if request.headers.get("x-api-key") != os.environ.get("API_KEY"):
        return respuesta({"ok": False, "error": "no autorizado", "code": 401}, 401)
    try:
        cuerpo = json_util.loads(request.get_data(as_text=True))
        op, col = cuerpo.get("op"), cuerpo.get("coleccion")
        if col not in COLECCIONES:
            raise ValueError(f"coleccion no permitida: {col}")
        revisar(cuerpo)
        c = db()[col]
        if op == "aggregate":
            res = list(c.aggregate(cuerpo.get("pipeline", [])))
        elif op == "insertOne":
            res = {"insertedId": c.insert_one(cuerpo["documento"]).inserted_id}
        elif op == "updateOne":
            r = c.update_one(oids(cuerpo["filtro"]), cuerpo["update"])
            res = {"matched": r.matched_count, "modified": r.modified_count}
        else:
            raise ValueError(f"operacion no permitida: {op}")
        return respuesta({"ok": True, "resultado": plano(res)})
    except DuplicateKeyError:
        return respuesta({"ok": False, "code": 11000,
                          "error": "Ya existe un registro para ese viaje y ese pasajero."}, 409)
    except WriteError as e:
        msg = "El documento no cumple el esquema de validacion" if e.code == 121 else str(e)
        return respuesta({"ok": False, "code": e.code, "error": msg}, 400)
    except (OperationFailure, PyMongoError, ValueError, KeyError) as e:
        return respuesta({"ok": False, "code": getattr(e, "code", 400), "error": str(e)}, 400)


if __name__ == "__main__":   # ejecucion local: python api/index.py
    import pathlib, sys
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "mongo"))
    for linea in (pathlib.Path(__file__).resolve().parents[2] / ".env").read_text().splitlines():
        if "=" in linea:
            k, v = linea.split("=", 1); os.environ.setdefault(k.strip(), v.strip())
    os.environ.setdefault("API_KEY", "local")
    app.run(port=8000)
