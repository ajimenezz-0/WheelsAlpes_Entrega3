"""Equivalente en Python (pymongo) de 01_crear_colecciones.js."""
import json, pathlib
from conexion import get_db

BASE = pathlib.Path(__file__).resolve().parent
COLECCIONES = ["perfiles", "recorridos", "resenas", "calificaciones_pasajero"]


def main():
    db = get_db()
    indices = json.loads((BASE / "indices.json").read_text(encoding="utf-8"))
    existentes = db.list_collection_names()
    for nombre in COLECCIONES:
        validator = json.loads((BASE / "esquemas" / f"{nombre}.json").read_text(encoding="utf-8"))
        if nombre in existentes:
            db.command("collMod", nombre, validator=validator,
                       validationLevel="strict", validationAction="error")
            print("collMod          ->", nombre)
        else:
            db.create_collection(nombre, validator=validator,
                                 validationLevel="strict", validationAction="error")
            print("createCollection ->", nombre)
        for ix in indices.get(nombre, []):
            db[nombre].create_index(list(ix["key"].items()), name=ix["name"],
                                    unique=ix.get("unique", False))
            print("   indice", ix["name"])
    print("Colecciones en", db.name, ":", sorted(db.list_collection_names()))


if __name__ == "__main__":
    main()
