"""
Escenario de prueba 1 (RF1 y RF2): intentar insertar/editar documentos que NO cumplen el
esquema de validacion. Todos deben ser rechazados. Genera tambien 03_pruebas_invalidas.js
(mongosh) y guarda la traza en resultados/pruebas_invalidas.txt.
"""
import pathlib, datetime as dt
from bson import ObjectId
from pymongo.errors import WriteError, DuplicateKeyError
from conexion import get_db
from consultas import to_js

BASE = pathlib.Path(__file__).resolve().parent
F = dt.datetime(2026, 11, 20, 15, 0)


def valida():
    return {"id_viaje": "V01500", "conductor": {"documento": "1000000003", "nombre": "Mateo Rodríguez Silva",
            "universidad": "Universidad de los Andes"}, "pasajero": {"documento": "2000000099", "nombre": "Prueba Pasajero"},
            "zona_origen": "Suba", "calificacion": 4, "comentario": "Buen viaje", "fecha_creacion": F,
            "estado": "publicada", "votos_utiles": 0}


def caso(desc, cambios=None, quitar=None):
    d = valida(); d.update(cambios or {})
    for k in quitar or []:
        d.pop(k)
    return desc, d


INSERTS = [
    caso("RF1 - calificacion fuera de rango (6 estrellas)", {"calificacion": 6}),
    caso("RF1 - calificacion 0", {"calificacion": 0}),
    caso("RF1 - calificacion decimal (4.5)", {"calificacion": 4.5}),
    caso("RF1 - sin comentario (obligatorio)", quitar=["comentario"]),
    caso("RF1 - comentario vacio", {"comentario": ""}),
    caso("RF1 - sin conductor", quitar=["conductor"]),
    caso("RF1 - estado no permitido", {"estado": "pendiente"}),
    caso("RF1 - estado eliminada sin marca de eliminacion", {"estado": "eliminada"}),
    caso("RF1 - fecha como texto", {"fecha_creacion": "2026-11-20"}),
    caso("RF1 - campo no definido en el esquema", {"likes_pagados": 100}),
]


def main():
    db = get_db()
    log = []
    def p(s):
        print(s); log.append(s)

    p("== INSERTS invalidos en resenas (RF1) ==")
    for desc, doc in INSERTS:
        try:
            r = db.resenas.insert_one(doc)
            p(f"[FALLO PRUEBA] {desc}: se inserto {r.inserted_id}")
            db.resenas.delete_one({"_id": r.inserted_id})
        except WriteError as e:
            p(f"[OK rechazado] {desc}: code {e.code} {e.details.get('errmsg')}")

    p("\n== Reseña duplicada para el mismo viaje y pasajero (RF1: no ha reseñado previamente) ==")
    existente = db.resenas.find_one({}, {"_id": 0})
    try:
        db.resenas.insert_one(dict(existente))
        p("[FALLO PRUEBA] se permitio duplicado")
    except DuplicateKeyError as e:
        p(f"[OK rechazado] duplicado: code {e.code} indice ux_resena_viaje_pasajero")

    p("\n== UPDATES invalidos (RF2: editar texto y calificacion) ==")
    objetivo = db.resenas.find_one({"estado": "publicada"})
    updates = [("RF2 - editar calificacion a 7", {"$set": {"calificacion": 7}}),
               ("RF2 - editar comentario a vacio", {"$set": {"comentario": ""}}),
               ("RF2 - editar calificacion como texto", {"$set": {"calificacion": "5"}}),
               ("RF2 - borrar el comentario", {"$unset": {"comentario": ""}})]
    for desc, upd in updates:
        try:
            db.resenas.update_one({"_id": objetivo["_id"]}, upd)
            p(f"[FALLO PRUEBA] {desc}: se actualizo")
        except WriteError as e:
            p(f"[OK rechazado] {desc}: code {e.code} {e.details.get('errmsg')}")

    p("\n== Calificacion de conductor a pasajero invalida (RF6) ==")
    try:
        db.calificaciones_pasajero.insert_one({"id_viaje": "V01500", "conductor": {"documento": "1000000003", "nombre": "x"},
                                               "pasajero": {"documento": "2000000099", "nombre": "y"},
                                               "calificacion": 5, "comentario": "x" * 301, "fecha_creacion": F})
        p("[FALLO PRUEBA] comentario > 300")
    except WriteError as e:
        p(f"[OK rechazado] comentario de mas de 300 caracteres: code {e.code}")

    p("\n== Control: documento valido SI se inserta (y se borra) ==")
    r = db.resenas.insert_one(valida()); p(f"[OK insertado] {r.inserted_id}")
    db.resenas.delete_one({"_id": r.inserted_id})
    (BASE / "resultados").mkdir(exist_ok=True)
    (BASE / "resultados" / "pruebas_invalidas.txt").write_text("\n".join(log), encoding="utf-8")

    # ------------------------------------------------------------------ script mongosh equivalente
    js = ["// 03_pruebas_invalidas.js - Escenario de prueba 1 (RF1, RF2): todos deben fallar con",
          "// 'Document failed validation' (code 121) o duplicate key (code 11000).",
          "// Ejecutar: mongosh \"<MONGO_URI>\" --file 03_pruebas_invalidas.js",
          "db = db.getSiblingDB('proyecto');",
          "function intentar(desc, fn) {",
          "  try { fn(); print('[FALLO PRUEBA] ' + desc + ': se acepto'); }",
          "  catch (e) { print('[OK rechazado] ' + desc + ' -> code ' + e.code + ' ' + e.errmsg); }",
          "}", ""]
    for desc, doc in INSERTS:
        js.append(f"intentar({to_js(desc)}, () => db.resenas.insertOne({to_js({k: v for k, v in doc.items() if k != '_id'}, 1, True)}));\n")
    js.append("const existente = db.resenas.findOne({}, { _id: 0 });")
    js.append("intentar('RF1 - resena duplicada mismo viaje/pasajero', () => db.resenas.insertOne(existente));\n")
    js.append("const objetivo = db.resenas.findOne({ estado: 'publicada' });")
    for desc, upd in updates:
        js.append(f"intentar({to_js(desc)}, () => db.resenas.updateOne({{ _id: objetivo._id }}, {to_js(upd, 0, True)}));")
    (BASE / "03_pruebas_invalidas.js").write_text("\n".join(js) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
