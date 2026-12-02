"""
Wheels Alpes - Entrega 3. Poblacion de datos consistente entre Oracle y MongoDB.

1. Lee DATOS.sql (datos reales de Oracle: estudiantes, conductores, pasajeros, vehiculos, viajes).
2. Genera viajes COMPLETADOS (con paradas y solicitudes ACEPTADAS) usando esos IDs reales y
   escribe oracle/02_viajes_finalizados.sql para cargarlos en Oracle (APEX > SQL Scripts).
3. Genera resenas, calificaciones y perfiles, y los carga en MongoDB (BD "proyecto").
4. Exporta todo a mongo/datos/*.json (Extended JSON, importable con mongoimport / Compass).

Uso:  python poblar.py "<ruta a DATOS.sql>"
Semilla fija -> siempre genera los mismos datos.
"""
import re, sys, json, random, pathlib, datetime as dt
from collections import defaultdict, Counter
from bson import ObjectId, json_util
from conexion import get_db

random.seed(20261201)
BASE = pathlib.Path(__file__).resolve().parent
RAIZ = BASE.parent
HOY = dt.datetime(2026, 12, 1)

# --------------------------------------------------------------------------- 1. leer Oracle
def leer_datos(ruta):
    texto = pathlib.Path(ruta).read_text(encoding="utf-8")
    def filas(tabla):
        for m in re.finditer(rf"INSERT INTO {tabla}\s*\(([^)]*)\)\s*VALUES\s*\((.*)\);", texto, re.I):
            cols = [c.strip().lower() for c in m.group(1).split(",")]
            vals = [v[1:-1] if v.startswith("'") else v.replace("DATE", "").strip()
                    for v in re.findall(r"DATE '[^']*'|'(?:[^']|'')*'|[^,\s][^,]*", m.group(2))]
            vals = [v.strip().strip("'") for v in vals]
            yield dict(zip(cols, vals))
    est = {e["documento_identidad"]: e for e in filas("estudiante")}
    cond = [c["documento_identidad"] for c in filas("conductor")]
    pas = [p["documento_identidad"] for p in filas("pasajero")]
    veh = {v["documento_identidad"]: v for v in filas("vehiculo")}
    viajes = list(filas("viaje"))
    paradas = list(filas("parada"))
    sols = list(filas("solicitud"))
    return est, cond, pas, veh, viajes, paradas, sols

# --------------------------------------------------------------------------- catalogos
ZONAS = {
    "Usaquén": ["Portal Norte", "Calle 153", "Unicentro", "Santa Bárbara"],
    "Chapinero": ["Calle 72 con 7", "Zona G", "Chapinero Alto"],
    "Suba": ["Portal Suba", "Niza", "Colina Campestre"],
    "Teusaquillo": ["Park Way", "Galerías", "Salitre"],
    "Engativá": ["Portal 80", "Boyacá Real", "Normandía"],
    "Kennedy": ["Portal Américas", "Castilla", "Timiza"],
    "Fontibón": ["Modelia", "Hayuelos"],
    "Barrios Unidos": ["Calle 80 con 30", "Polo Club"],
}
DIRS = ["Calle 26 # 13-20", "Carrera 7 # 40-62", "Carrera 1 # 18A-12", "Calle 45 # 30-15",
        "Avenida Boyacá # 64-30", "Calle 100 # 15-10", "Carrera 15 # 85-20", "Calle 63 # 24-11"]
POS = ["Muy puntual y amable, el carro estaba limpio.", "Excelente conductor, maneja con mucha precaución.",
       "Todo bien, buena conversación y llegamos a tiempo.", "Muy recomendado, respetó la parada acordada.",
       "Gran experiencia, buena música y conducción tranquila.", "Llegó antes de la hora, muy organizado."]
MED = ["Buen viaje, aunque salimos unos minutos tarde.", "Cumplió, pero el carro estaba algo desordenado.",
       "Normal, sin novedades.", "Bien en general, la ruta fue un poco larga."]
NEG = ["Llegó 20 minutos tarde y no avisó.", "Manejó muy rápido, me sentí inseguro.",
       "Canceló mi parada a última hora.", "Poco amable y con el volumen de la música muy alto."]
OFENS = ["Comentario ofensivo eliminado por moderación: lenguaje inapropiado hacia el conductor."]
RESP_POS = ["¡Gracias! Fue un gusto llevarte.", "Muchas gracias por tu comentario, ¡nos vemos pronto!"]
RESP_NEG = ["Lamento lo sucedido, hubo un trancón inesperado. Mejoraré la comunicación.",
            "Gracias por la retroalimentación, lo tendré en cuenta."]
CAL_PAS = ["Puntual en la parada.", "Muy respetuoso.", "Llegó tarde a la parada.", "Excelente pasajero.", None, None]


def nombre(e):
    return f'{e["nombres"]} {e["apellidos"]}'


def estrellas(base):
    return max(1, min(5, round(random.gauss(base, 0.8))))


# --------------------------------------------------------------------------- 2. generar viajes
def generar(est, cond, pas, veh):
    perfil_cond = {}
    zonas = list(ZONAS)
    for i, c in enumerate(cond):
        perfil_cond[c] = {
            "zona": zonas[i % len(zonas)],
            "base": random.choice([4.6, 4.4, 4.1, 3.8, 3.4, 2.8]),
            "tendencia": random.choice([-0.06, 0, 0, 0.05, 0.08]),   # cambio de base por mes
            "activo_hasta": HOY if i not in (17, 18) else dt.datetime(2026, 5, 31),
            "prob_responde": random.choice([0.1, 0.3, 0.6, 0.85]),
        }
    viajes, paradas, solicitudes = [], [], []
    nv = ns = np_ = 0
    dia = dt.datetime(2025, 1, 13)
    while dia < HOY:
        if dia.weekday() < 6:
            for c in random.sample(cond, k=random.randint(1, 3)):
                pc = perfil_cond[c]
                if dia > pc["activo_hasta"]:
                    continue
                nv += 1
                zona = pc["zona"] if random.random() < 0.8 else random.choice(zonas)
                v = {
                    "id_viaje": f"V{nv + 1000:05d}", "placa": veh[c]["placa"],
                    "hora_salida": random.choice([600, 630, 700, 730, 1200, 1700, 1800]),
                    "punto_origen": random.choice(ZONAS[zona]), "zona": zona,
                    "tarifa": random.choice([4000, 5000, 6000, 7000, 8000]),
                    "distancia_km": round(random.uniform(5, 22), 1), "fecha": dia,
                    "duracion": random.randint(20, 70), "conductor": c, "pasajeros": [],
                }
                cupos = int(veh[c].get("cupos_totales", 4))
                for p in random.sample(pas, k=random.randint(1, min(4, cupos))):
                    np_ += 1; ns += 1
                    par = {"id_parada": f"P{np_ + 1000:05d}", "id_viaje": v["id_viaje"],
                           "direccion": random.choice(DIRS), "localidad": random.choice(zonas)}
                    sol = {"id_solicitud": f"S{ns + 1000:05d}", "documento": p,
                           "id_parada": par["id_parada"], "costo": v["tarifa"],
                           "fecha": dia - dt.timedelta(days=random.randint(1, 3))}
                    paradas.append(par); solicitudes.append(sol)
                    v["pasajeros"].append((p, sol["id_solicitud"], par["id_parada"]))
                v["cupos_disponibles"] = cupos - len(v["pasajeros"])
                viajes.append(v)
        dia += dt.timedelta(days=random.choice([1, 2, 3]))
    return perfil_cond, viajes, paradas, solicitudes


# --------------------------------------------------------------------------- 3. script Oracle
def q(s):
    return "'" + str(s).replace("'", "''") + "'"


def escribir_oracle(viajes, paradas, solicitudes):
    out = ["-- Wheels Alpes - Entrega 3: viajes COMPLETADOS generados para que Oracle y MongoDB",
           "-- compartan los mismos id_viaje / id_parada / id_solicitud. Generado por mongo/poblar.py",
           "-- Ejecutar en APEX > SQL Workshop > SQL Scripts DESPUES de DATOS.sql.", "SET DEFINE OFF;", ""]
    for v in viajes:
        out.append("INSERT INTO viaje (id_viaje, placa, hora_salida, punto_origen, tarifa, cupos_disponibles, "
                   "estado, distancia_km, duracion_minutos, fecha) VALUES ("
                   f"{q(v['id_viaje'])}, {q(v['placa'])}, {v['hora_salida']}, {q(v['punto_origen'])}, "
                   f"{v['tarifa']}, {v['cupos_disponibles']}, 'COMPLETADO', {v['distancia_km']}, "
                   f"{v['duracion']}, DATE '{v['fecha']:%Y-%m-%d}');")
    for p in paradas:
        out.append(f"INSERT INTO parada (id_parada, id_viaje, direccion, localidad) VALUES ("
                   f"{q(p['id_parada'])}, {q(p['id_viaje'])}, {q(p['direccion'])}, {q(p['localidad'])});")
    for s in solicitudes:
        out.append("INSERT INTO solicitud (id_solicitud, documento_identidad, id_parada, estado, costo_calculado, "
                   f"fecha_solicitud) VALUES ({q(s['id_solicitud'])}, {q(s['documento'])}, {q(s['id_parada'])}, "
                   f"'ACEPTADA', {s['costo']}, DATE '{s['fecha']:%Y-%m-%d}');")
    out += ["", "COMMIT;"]
    ruta = RAIZ / "oracle" / "02_viajes_completados.sql"
    ruta.parent.mkdir(exist_ok=True)
    ruta.write_text("\n".join(out), encoding="utf-8")
    return ruta


# --------------------------------------------------------------------------- 4. documentos Mongo
def documentos(est, cond, pas, veh, perfil_cond, viajes, viajes_orig, paradas_orig, sols_orig):
    recorridos, resenas, califs = [], [], []
    for v in viajes:
        c = est[v["conductor"]]
        recorridos.append({
            "_id": v["id_viaje"], "fecha": v["fecha"], "hora_salida": int(v["hora_salida"]),
            "punto_origen": v["punto_origen"], "zona_origen": v["zona"], "placa": v["placa"],
            "tarifa": float(v["tarifa"]), "distancia_km": float(v["distancia_km"]), "estado": "completado",
            "conductor": {"documento": v["conductor"], "nombre": nombre(c)},
            "pasajeros": [{"documento": p, "nombre": nombre(est[p]), "id_solicitud": s, "id_parada": pa}
                          for p, s, pa in v["pasajeros"]],
        })
        pc = perfil_cond[v["conductor"]]
        meses = (v["fecha"].year - 2025) * 12 + v["fecha"].month - 1
        base = max(1.5, min(4.9, pc["base"] + pc["tendencia"] * meses))
        for p, _, _ in v["pasajeros"]:
            fecha_r = v["fecha"] + dt.timedelta(hours=random.randint(2, 60))
            if random.random() < 0.85 and fecha_r < HOY:
                cal = estrellas(base)
                texto = random.choice(POS if cal >= 4 else MED if cal == 3 else NEG)
                r = {"_id": ObjectId.from_datetime(fecha_r), "id_viaje": v["id_viaje"],
                     "conductor": {"documento": v["conductor"], "nombre": nombre(c), "universidad": c["universidad"]},
                     "pasajero": {"documento": p, "nombre": nombre(est[p])},
                     "zona_origen": v["zona"], "calificacion": cal, "comentario": texto,
                     "fecha_creacion": fecha_r, "estado": "publicada",
                     "votos_utiles": random.randint(0, 25 if cal <= 2 else 12)}
                r["_id"] = ObjectId()
                if random.random() < 0.12:
                    r["fecha_edicion"] = fecha_r + dt.timedelta(days=random.randint(1, 10))
                if random.random() < pc["prob_responde"]:
                    r["respuesta"] = {"texto": random.choice(RESP_POS if cal >= 4 else RESP_NEG),
                                      "fecha_creacion": fecha_r + dt.timedelta(days=random.randint(0, 5))}
                x = random.random()
                if x < 0.03:
                    r["estado"] = "eliminada"; r["comentario"] = random.choice(OFENS); r["calificacion"] = 1
                    r["eliminacion"] = {"por": "conductor", "fecha": fecha_r + dt.timedelta(days=2),
                                        "motivo": "Viola las políticas de convivencia digital"}
                elif x < 0.05:
                    r["estado"] = "eliminada"
                    r["eliminacion"] = {"por": "pasajero", "fecha": fecha_r + dt.timedelta(days=4)}
                elif x < 0.10 and cal == 5:
                    r["estado"] = "destacada"
                resenas.append(r)
            if random.random() < 0.80 and fecha_r < HOY:
                doc = {"_id": ObjectId(), "id_viaje": v["id_viaje"],
                       "conductor": {"documento": v["conductor"], "nombre": nombre(c)},
                       "pasajero": {"documento": p, "nombre": nombre(est[p])},
                       "calificacion": estrellas(4.2), "fecha_creacion": fecha_r + dt.timedelta(hours=1)}
                com = random.choice(CAL_PAS)
                if com:
                    doc["comentario"] = com
                califs.append(doc)

    # viajes originales de DATOS.sql (programados) para mantener la copia completa
    for vo in viajes_orig:
        cdoc = next(k for k, vv in veh.items() if vv["placa"] == vo["placa"])
        pars = [p for p in paradas_orig if p["id_viaje"] == vo["id_viaje"]]
        pasj = [(s["documento_identidad"], s["id_solicitud"], s["id_parada"])
                for s in sols_orig if s["id_parada"] in {p["id_parada"] for p in pars}]
        recorridos.append({
            "_id": vo["id_viaje"], "fecha": dt.datetime.fromisoformat(vo["fecha"].strip().strip("'")),
            "hora_salida": int(vo["hora_salida"]), "punto_origen": vo["punto_origen"],
            "zona_origen": pars[0]["localidad"] if pars else "Sin zona", "placa": vo["placa"],
            "tarifa": float(vo["tarifa"]), "distancia_km": float(vo.get("distancia_km") or 0),
            "estado": "programado", "conductor": {"documento": cdoc, "nombre": nombre(est[cdoc])},
            "pasajeros": [{"documento": p, "nombre": nombre(est[p]), "id_solicitud": s, "id_parada": pa}
                          for p, s, pa in pasj],
        })

    # perfiles (patron computado)
    rc = defaultdict(lambda: Counter()); rp = defaultdict(lambda: Counter())
    for r in resenas:
        k = r["conductor"]["documento"]
        if r["estado"] == "eliminada":
            rc[k]["eliminadas"] += 1
        else:
            rc[k]["total"] += 1; rc[k]["suma"] += r["calificacion"]
            rc[k]["respondidas"] += 1 if "respuesta" in r else 0
        rp[r["pasajero"]["documento"]]["escritas"] += 0 if r["estado"] == "eliminada" else 1
    for cdoc in califs:
        k = cdoc["pasajero"]["documento"]
        rp[k]["total"] += 1; rp[k]["suma"] += cdoc["calificacion"]
    zona_principal = {c: Counter(v["zona"] for v in viajes if v["conductor"] == c).most_common(1)[0][0]
                      for c in cond}
    perfiles = []
    for doc, e in est.items():
        roles = (["conductor"] if doc in cond else []) + (["pasajero"] if doc in pas else [])
        if not roles:
            continue
        p = {"_id": doc, "nombre": e["nombres"], "apellido": e["apellidos"], "universidad": e["universidad"],
             "programa": e["programa"], "correo_institucional": e["correo_institucional"], "roles": roles,
             "fecha_actualizacion": HOY}
        if doc in cond:
            k = rc[doc]
            p["conductor"] = {"activo": perfil_cond[doc]["activo_hasta"] >= HOY,
                              "zona_principal": zona_principal[doc], "placas": [veh[doc]["placa"]]}
            p["resumen_conductor"] = {"total_resenas": k["total"], "suma_calificaciones": k["suma"],
                                      "promedio": round(k["suma"] / k["total"], 2) if k["total"] else 0.0,
                                      "respondidas": k["respondidas"], "eliminadas": k["eliminadas"]}
        if doc in pas:
            k = rp[doc]
            p["resumen_pasajero"] = {"total_calificaciones": k["total"], "suma_calificaciones": k["suma"],
                                     "promedio": round(k["suma"] / k["total"], 2) if k["total"] else 0.0,
                                     "resenas_escritas": k["escritas"]}
        perfiles.append(p)
    return perfiles, recorridos, resenas, califs


def main():
    ruta = sys.argv[1] if len(sys.argv) > 1 else str(pathlib.Path.home() / "OneDrive/Desktop/DATOS.sql")
    est, cond, pas, veh, viajes_o, paradas_o, sols_o = leer_datos(ruta)
    print(f"Oracle: {len(est)} estudiantes, {len(cond)} conductores, {len(pas)} pasajeros, {len(veh)} vehiculos")
    perfil_cond, viajes, paradas, sols = generar(est, cond, pas, veh)
    print("Script Oracle ->", escribir_oracle(viajes, paradas, sols),
          f"({len(viajes)} viajes, {len(paradas)} paradas, {len(sols)} solicitudes)")
    cols = dict(zip(["perfiles", "recorridos", "resenas", "calificaciones_pasajero"],
                    documentos(est, cond, pas, veh, perfil_cond, viajes, viajes_o, paradas_o, sols_o)))
    db = get_db()
    (BASE / "datos").mkdir(exist_ok=True)
    for nombre_col, docs in cols.items():
        db[nombre_col].delete_many({})
        db[nombre_col].insert_many(docs, ordered=True)
        (BASE / "datos" / f"{nombre_col}.json").write_text(
            json_util.dumps(docs, json_options=json_util.RELAXED_JSON_OPTIONS, ensure_ascii=False, indent=1),
            encoding="utf-8")
        print(f"MongoDB {nombre_col:25s} -> {db[nombre_col].count_documents({})} documentos")


if __name__ == "__main__":
    main()
