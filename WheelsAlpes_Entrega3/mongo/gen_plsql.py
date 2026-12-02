"""
Genera oracle/03_pkg_mongo_resenas.sql: paquetes PKG_MONGO (cliente HTTP de la API puente) y
PKG_RESENAS (RF1-RF9, RFC1-RFC3, RFA1-RFA2). Los pipelines de consulta se toman de consultas.py
(los mismos que se documentan y ejecutan en mongo/consultas/*.js) con marcadores @X@.
"""
import pathlib, datetime as dt
from bson import json_util
import consultas as C

RAIZ = pathlib.Path(__file__).resolve().parent.parent
D1, D2 = dt.datetime(1999, 1, 1), dt.datetime(1999, 1, 2)


def js(col_pipeline):
    col, pipe = col_pipeline
    s = json_util.dumps(pipe, ensure_ascii=False)
    return col, s.replace("1999-01-01T00:00:00Z", "@DESDE@").replace("1999-01-02T00:00:00Z", "@HASTA@")


LECTURAS = {
    "RFC1": js(C.rfc1(D1, D2)),
    "RFC1_ZONA": js(C.rfc1(D1, D2, zona="@ZONA@")),
    "RFC2": js(C.rfc2("@COND@", 1999)),
    "RFC3": js(C.rfc3("@UNIV@")),
    "RFA1": js(C.rfa1("@COND@", D1, D2)),
    "RFA2": js(C.rfa2("@PAS@", D1, D2)),
}
# RFC2 usa D(anio,1,1) y D(anio+1,1,1): 1999 -> @DESDE@ y 2000-01-01 -> @HASTA@
LECTURAS["RFC2"] = (LECTURAS["RFC2"][0], LECTURAS["RFC2"][1].replace("2000-01-01T00:00:00Z", "@HASTA@"))

PROY_RESENA = {"_id": 1, "id_viaje": 1, "fecha": "$fecha_creacion", "calificacion": 1, "comentario": 1,
               "estado": 1, "votos_utiles": 1, "conductor": "$conductor.nombre", "pasajero": "$pasajero.nombre",
               "respuesta": {"$ifNull": ["$respuesta.texto", ""]},
               "respondida": {"$cond": [{"$ifNull": ["$respuesta", False]}, "SI", "NO"]},
               "eliminada_por": {"$ifNull": ["$eliminacion.por", ""]}}
publicas = {"$in": ["publicada", "destacada"]}
LECTURAS.update({
    # RF4: perfil publico del conductor, por fecha o por utilidad (APEX pagina el reporte)
    "RF4_FECHA": ("resenas", json_util.dumps([{"$match": {"conductor.documento": "@COND@", "estado": publicas}},
                                               {"$sort": {"fecha_creacion": -1}}, {"$project": PROY_RESENA}])),
    "RF4_UTIL": ("resenas", json_util.dumps([{"$match": {"conductor.documento": "@COND@", "estado": publicas}},
                                              {"$sort": {"votos_utiles": -1, "fecha_creacion": -1}}, {"$project": PROY_RESENA}])),
    "RF4_RESUMEN": ("perfiles", json_util.dumps([{"$match": {"_id": "@COND@"}},
                                                  {"$project": {"_id": 0, "promedio": "$resumen_conductor.promedio",
                                                                "total": "$resumen_conductor.total_resenas"}}])),
    # RF5: historial del pasajero
    "RF5": ("resenas", json_util.dumps([{"$match": {"pasajero.documento": "@PAS@"}},
                                         {"$sort": {"fecha_creacion": -1}}, {"$project": PROY_RESENA}])),
    # RF9: resenas recibidas por el conductor (todas), por fecha o por calificacion
    "RF9_FECHA": ("resenas", json_util.dumps([{"$match": {"conductor.documento": "@COND@"}},
                                               {"$sort": {"fecha_creacion": -1}}, {"$project": PROY_RESENA}])),
    "RF9_CALIF": ("resenas", json_util.dumps([{"$match": {"conductor.documento": "@COND@"}},
                                               {"$sort": {"calificacion": -1, "fecha_creacion": -1}}, {"$project": PROY_RESENA}])),
    # RF6: calificaciones que ya dio el conductor (para listar pendientes)
    "RF6_HECHAS": ("calificaciones_pasajero", json_util.dumps([{"$match": {"conductor.documento": "@COND@"}},
        {"$project": {"_id": 0, "id_viaje": 1, "pasajero": "$pasajero.documento"}}])),
    "RF1_HECHAS": ("resenas", json_util.dumps([{"$match": {"pasajero.documento": "@PAS@"}},
        {"$project": {"_id": 0, "id_viaje": 1}}])),
    "ZONA_VIAJE": ("recorridos", json_util.dumps([{"$match": {"_id": "@VIAJE@"}}, {"$project": {"_id": 0, "zona_origen": 1}}])),
})

# perfiles computados: se recalculan con $merge tras cada escritura
REFRESCAR_CONDUCTOR = json_util.dumps([
    {"$match": {"conductor.documento": "@COND@"}},
    {"$group": {"_id": "$conductor.documento",
                "total": {"$sum": {"$cond": [{"$ne": ["$estado", "eliminada"]}, 1, 0]}},
                "suma": {"$sum": {"$cond": [{"$ne": ["$estado", "eliminada"]}, "$calificacion", 0]}},
                "respondidas": {"$sum": {"$cond": [{"$and": [{"$ne": ["$estado", "eliminada"]},
                                                             {"$ifNull": ["$respuesta", False]}]}, 1, 0]}},
                "eliminadas": {"$sum": {"$cond": [{"$eq": ["$estado", "eliminada"]}, 1, 0]}}}},
    {"$project": {"resumen_conductor": {
        "total_resenas": "$total", "suma_calificaciones": "$suma",
        "promedio": {"$cond": [{"$gt": ["$total", 0]}, {"$round": [{"$divide": ["$suma", "$total"]}, 2]}, 0.0]},
        "respondidas": "$respondidas", "eliminadas": "$eliminadas"}, "fecha_actualizacion": "$$NOW"}},
    {"$merge": {"into": "perfiles", "on": "_id", "whenMatched": "merge", "whenNotMatched": "discard"}}])
REFRESCAR_PASAJERO = json_util.dumps([
    {"$match": {"pasajero.documento": "@PAS@"}},
    {"$project": {"c": "$calificacion", "t": "r"}},
    {"$unionWith": {"coll": "resenas", "pipeline": [
        {"$match": {"pasajero.documento": "@PAS@", "estado": {"$ne": "eliminada"}}}, {"$project": {"t": "e"}}]}},
    {"$group": {"_id": None, "total": {"$sum": {"$cond": [{"$eq": ["$t", "r"]}, 1, 0]}},
                "suma": {"$sum": {"$cond": [{"$eq": ["$t", "r"]}, "$c", 0]}},
                "escritas": {"$sum": {"$cond": [{"$eq": ["$t", "e"]}, 1, 0]}}}},
    {"$project": {"_id": {"$literal": "@PAS@"}, "resumen_pasajero": {
        "total_calificaciones": "$total", "suma_calificaciones": "$suma",
        "promedio": {"$cond": [{"$gt": ["$total", 0]}, {"$round": [{"$divide": ["$suma", "$total"]}, 2]}, 0.0]},
        "resenas_escritas": "$escritas"}, "fecha_actualizacion": "$$NOW"}},
    {"$merge": {"into": "perfiles", "on": "_id", "whenMatched": "merge", "whenNotMatched": "discard"}}])


def q(s):
    assert "~'" not in s
    return "q'~" + s + "~'"


def main():
    consts = "\n".join(f"  c_{k.lower():12s} CONSTANT VARCHAR2(32767) := {q(v)};" for k, (col, v) in LECTURAS.items())
    cols = "\n".join(f"    WHEN '{k}' THEN RETURN '{col}';" for k, (col, v) in LECTURAS.items())
    pipes = "\n".join(f"    WHEN '{k}' THEN RETURN c_{k.lower()};" for k in LECTURAS)
    sql = TEMPLATE.replace("@@CONSTS@@", consts).replace("@@COLS@@", cols).replace("@@PIPES@@", pipes) \
        .replace("@@REFC@@", q(REFRESCAR_CONDUCTOR)).replace("@@REFP@@", q(REFRESCAR_PASAJERO))
    out = RAIZ / "oracle" / "03_pkg_mongo_resenas.sql"
    out.write_text(sql, encoding="utf-8")
    print("->", out, len(sql), "caracteres")


TEMPLATE = r"""-- =====================================================================
-- Wheels Alpes - Entrega 3: integracion APEX <-> MongoDB
-- PKG_MONGO   : cliente HTTP de la API puente (APEX_WEB_SERVICE)
-- PKG_RESENAS : RF1-RF9 (escrituras con reglas de negocio) y RFC/RFA (lecturas)
-- Generado por mongo/gen_plsql.py. Ejecutar en SQL Workshop > SQL Scripts.
-- Despues de publicar la API, configure:
--   UPDATE config_wheels SET valor = 'https://<servicio>.onrender.com/api/mongo' WHERE clave = 'API_URL';
--   UPDATE config_wheels SET valor = '<API_KEY>' WHERE clave = 'API_KEY';  COMMIT;
-- =====================================================================
MERGE INTO config_wheels c USING (SELECT 'API_URL' clave, 'https://CAMBIAR.onrender.com/api/mongo' valor FROM dual
                                  UNION ALL SELECT 'API_KEY', 'CAMBIAR' FROM dual) s
ON (c.clave = s.clave) WHEN NOT MATCHED THEN INSERT (clave, valor) VALUES (s.clave, s.valor);
COMMIT;

CREATE OR REPLACE PACKAGE pkg_mongo AS
  FUNCTION s(p IN VARCHAR2) RETURN VARCHAR2;                         -- literal JSON string
  FUNCTION fecha(p IN DATE) RETURN VARCHAR2;                         -- {"$date": "..."}
  FUNCTION ahora RETURN VARCHAR2;
  FUNCTION llamar(p_cuerpo IN CLOB) RETURN CLOB;                     -- devuelve "resultado"
  FUNCTION aggregate(p_coleccion IN VARCHAR2, p_pipeline IN CLOB) RETURN CLOB;
  FUNCTION insert_one(p_coleccion IN VARCHAR2, p_documento IN CLOB) RETURN VARCHAR2;
  FUNCTION update_one(p_coleccion IN VARCHAR2, p_filtro IN CLOB, p_update IN CLOB) RETURN NUMBER;
END pkg_mongo;
/
CREATE OR REPLACE PACKAGE BODY pkg_mongo AS
  FUNCTION cfg(p_clave IN VARCHAR2) RETURN VARCHAR2 IS v VARCHAR2(4000);
  BEGIN SELECT valor INTO v FROM config_wheels WHERE clave = p_clave; RETURN v; END;

  FUNCTION s(p IN VARCHAR2) RETURN VARCHAR2 IS
  BEGIN RETURN CASE WHEN p IS NULL THEN 'null' ELSE '"' || apex_escape.json(p) || '"' END; END;

  FUNCTION fecha(p IN DATE) RETURN VARCHAR2 IS
  BEGIN RETURN '{"$date": "' || TO_CHAR(p, 'YYYY-MM-DD"T"HH24:MI:SS"Z"') || '"}'; END;

  FUNCTION ahora RETURN VARCHAR2 IS
  BEGIN RETURN fecha(CAST(SYS_EXTRACT_UTC(SYSTIMESTAMP) AS DATE)); END;

  FUNCTION llamar(p_cuerpo IN CLOB) RETURN CLOB IS
    v_resp CLOB;
  BEGIN
    apex_web_service.clear_request_headers;
    apex_web_service.set_request_headers(
      p_name_01 => 'Content-Type', p_value_01 => 'application/json',
      p_name_02 => 'x-api-key',    p_value_02 => cfg('API_KEY'));
    v_resp := apex_web_service.make_rest_request(
      p_url => cfg('API_URL'), p_http_method => 'POST', p_body => p_cuerpo, p_transfer_timeout => 90);
    IF apex_web_service.g_status_code <> 200 THEN
      RAISE_APPLICATION_ERROR(-20100, 'MongoDB: ' ||
        NVL(JSON_VALUE(v_resp, '$.error'), 'HTTP ' || apex_web_service.g_status_code || ' ' || SUBSTR(v_resp, 1, 300)));
    END IF;
    RETURN JSON_QUERY(v_resp, '$.resultado' RETURNING CLOB);
  END;

  FUNCTION aggregate(p_coleccion IN VARCHAR2, p_pipeline IN CLOB) RETURN CLOB IS
  BEGIN
    RETURN llamar('{"op": "aggregate", "coleccion": ' || s(p_coleccion) || ', "pipeline": ' || p_pipeline || '}');
  END;

  FUNCTION insert_one(p_coleccion IN VARCHAR2, p_documento IN CLOB) RETURN VARCHAR2 IS
  BEGIN
    RETURN JSON_VALUE(llamar('{"op": "insertOne", "coleccion": ' || s(p_coleccion) || ', "documento": ' || p_documento || '}'),
                      '$.insertedId');
  END;

  FUNCTION update_one(p_coleccion IN VARCHAR2, p_filtro IN CLOB, p_update IN CLOB) RETURN NUMBER IS
  BEGIN
    RETURN JSON_VALUE(llamar('{"op": "updateOne", "coleccion": ' || s(p_coleccion) || ', "filtro": ' || p_filtro ||
                             ', "update": ' || p_update || '}'), '$.matched' RETURNING NUMBER);
  END;
END pkg_mongo;
/

CREATE OR REPLACE PACKAGE pkg_resenas AS
  -- lecturas (devuelven el arreglo JSON de documentos resultantes)
  FUNCTION consulta(p_clave IN VARCHAR2, p_desde IN VARCHAR2 DEFAULT NULL, p_hasta IN VARCHAR2 DEFAULT NULL,
                    p_cond IN VARCHAR2 DEFAULT NULL, p_pas IN VARCHAR2 DEFAULT NULL, p_zona IN VARCHAR2 DEFAULT NULL,
                    p_univ IN VARCHAR2 DEFAULT NULL, p_viaje IN VARCHAR2 DEFAULT NULL) RETURN CLOB;
  FUNCTION pipeline_texto(p_clave IN VARCHAR2) RETURN CLOB;          -- para mostrar el pipeline en APEX
  -- RF1-RF3 (pasajero)
  PROCEDURE crear_resena(p_usuario IN VARCHAR2, p_viaje IN VARCHAR2, p_calif IN NUMBER, p_comentario IN VARCHAR2);
  PROCEDURE editar_resena(p_usuario IN VARCHAR2, p_id IN VARCHAR2, p_calif IN NUMBER, p_comentario IN VARCHAR2);
  PROCEDURE eliminar_resena_pasajero(p_usuario IN VARCHAR2, p_id IN VARCHAR2);
  -- RF6-RF8 (conductor)
  PROCEDURE calificar_pasajero(p_usuario IN VARCHAR2, p_viaje_pasajero IN VARCHAR2, p_calif IN NUMBER, p_comentario IN VARCHAR2);
  PROCEDURE responder_resena(p_usuario IN VARCHAR2, p_id IN VARCHAR2, p_texto IN VARCHAR2);
  PROCEDURE eliminar_resena_conductor(p_usuario IN VARCHAR2, p_id IN VARCHAR2, p_motivo IN VARCHAR2);
  PROCEDURE destacar_resena(p_usuario IN VARCHAR2, p_id IN VARCHAR2);
END pkg_resenas;
/
CREATE OR REPLACE PACKAGE BODY pkg_resenas AS
@@CONSTS@@
  c_refrescar_c CONSTANT VARCHAR2(32767) := @@REFC@@;
  c_refrescar_p CONSTANT VARCHAR2(32767) := @@REFP@@;

  FUNCTION coleccion(p_clave IN VARCHAR2) RETURN VARCHAR2 IS
  BEGIN
    CASE p_clave
@@COLS@@
    END CASE;
  END;

  FUNCTION pipeline_texto(p_clave IN VARCHAR2) RETURN CLOB IS
  BEGIN
    CASE p_clave
@@PIPES@@
    END CASE;
  END;

  FUNCTION fecha_iso(p IN VARCHAR2, p_def IN DATE) RETURN VARCHAR2 IS
  BEGIN
    RETURN TO_CHAR(NVL(TO_DATE(p, 'YYYY-MM-DD'), p_def), 'YYYY-MM-DD"T"HH24:MI:SS"Z"');
  END;

  FUNCTION consulta(p_clave IN VARCHAR2, p_desde IN VARCHAR2 DEFAULT NULL, p_hasta IN VARCHAR2 DEFAULT NULL,
                    p_cond IN VARCHAR2 DEFAULT NULL, p_pas IN VARCHAR2 DEFAULT NULL, p_zona IN VARCHAR2 DEFAULT NULL,
                    p_univ IN VARCHAR2 DEFAULT NULL, p_viaje IN VARCHAR2 DEFAULT NULL) RETURN CLOB IS
    v_clave VARCHAR2(30) := p_clave;
    v_p     CLOB;
  BEGIN
    IF p_clave = 'RFC1' AND p_zona IS NOT NULL THEN v_clave := 'RFC1_ZONA'; END IF;
    v_p := pipeline_texto(v_clave);
    IF v_clave = 'RFC2' THEN   -- p_desde = anio
      v_p := REPLACE(v_p, '@DESDE@', NVL(p_desde, TO_CHAR(SYSDATE, 'YYYY')) || '-01-01T00:00:00Z');
      v_p := REPLACE(v_p, '@HASTA@', TO_CHAR(TO_NUMBER(NVL(p_desde, TO_CHAR(SYSDATE, 'YYYY'))) + 1) || '-01-01T00:00:00Z');
    ELSE
      v_p := REPLACE(v_p, '@DESDE@', fecha_iso(p_desde, DATE '2000-01-01'));
      v_p := REPLACE(v_p, '@HASTA@', fecha_iso(p_hasta, TRUNC(SYSDATE) + 1));
    END IF;
    v_p := REPLACE(v_p, '"@COND@"',  pkg_mongo.s(p_cond));
    v_p := REPLACE(v_p, '"@PAS@"',   pkg_mongo.s(p_pas));
    v_p := REPLACE(v_p, '"@ZONA@"',  pkg_mongo.s(p_zona));
    v_p := REPLACE(v_p, '"@UNIV@"',  pkg_mongo.s(p_univ));
    v_p := REPLACE(v_p, '"@VIAJE@"', pkg_mongo.s(p_viaje));
    RETURN pkg_mongo.aggregate(coleccion(v_clave), v_p);
  END;

  PROCEDURE refrescar(p_cond IN VARCHAR2, p_pas IN VARCHAR2) IS v CLOB;
  BEGIN
    IF p_cond IS NOT NULL THEN
      v := pkg_mongo.aggregate('resenas', REPLACE(c_refrescar_c, '"@COND@"', pkg_mongo.s(p_cond)));
    END IF;
    IF p_pas IS NOT NULL THEN
      v := pkg_mongo.aggregate('calificaciones_pasajero', REPLACE(c_refrescar_p, '"@PAS@"', pkg_mongo.s(p_pas)));
    END IF;
  END;

  PROCEDURE validar_calif(p_calif IN NUMBER) IS
  BEGIN
    IF p_calif IS NULL OR p_calif NOT IN (1, 2, 3, 4, 5) THEN
      RAISE_APPLICATION_ERROR(-20201, 'La calificación debe ser un entero de 1 a 5 estrellas.');
    END IF;
  END;

  FUNCTION nombre(p_doc IN VARCHAR2) RETURN VARCHAR2 IS v VARCHAR2(201);
  BEGIN SELECT nombres || ' ' || apellidos INTO v FROM estudiante WHERE documento_identidad = p_doc; RETURN v; END;

  FUNCTION filtro_id(p_id IN VARCHAR2, p_campo IN VARCHAR2, p_doc IN VARCHAR2) RETURN VARCHAR2 IS
  BEGIN
    RETURN '{"_id": {"$oid": ' || pkg_mongo.s(p_id) || '}, "' || p_campo || '": ' || pkg_mongo.s(p_doc) ||
           ', "estado": {"$ne": "eliminada"}}';
  END;

  FUNCTION conductor_de(p_id IN VARCHAR2) RETURN VARCHAR2 IS v CLOB;
  BEGIN
    v := pkg_mongo.aggregate('resenas', '[{"$match": {"_id": {"$oid": ' || pkg_mongo.s(p_id) ||
                             '}}}, {"$project": {"_id": 0, "c": "$conductor.documento"}}]');
    RETURN JSON_VALUE(v, '$[0].c');
  END;

  -- RF1: el pasajero debe haber participado (solicitud ACEPTADA) en un viaje COMPLETADO de ese conductor
  PROCEDURE crear_resena(p_usuario IN VARCHAR2, p_viaje IN VARCHAR2, p_calif IN NUMBER, p_comentario IN VARCHAR2) IS
    v_pas VARCHAR2(20) := fn_documento(p_usuario);
    v_cond VARCHAR2(20); v_univ VARCHAR2(100); v_zona VARCHAR2(50); v_id VARCHAR2(30);
  BEGIN
    validar_calif(p_calif);
    IF TRIM(p_comentario) IS NULL THEN
      RAISE_APPLICATION_ERROR(-20202, 'Debe escribir un comentario sobre el viaje.');
    END IF;
    BEGIN
      SELECT ve.documento_identidad, ec.universidad, MIN(p.localidad)
        INTO v_cond, v_univ, v_zona
        FROM viaje v JOIN vehiculo ve ON ve.placa = v.placa
        JOIN estudiante ec ON ec.documento_identidad = ve.documento_identidad
        JOIN parada p ON p.id_viaje = v.id_viaje
        JOIN solicitud s ON s.id_parada = p.id_parada
       WHERE v.id_viaje = p_viaje AND v.estado = 'COMPLETADO'
         AND s.documento_identidad = v_pas AND s.estado = 'ACEPTADA'
       GROUP BY ve.documento_identidad, ec.universidad;
    EXCEPTION WHEN NO_DATA_FOUND THEN
      RAISE_APPLICATION_ERROR(-20203, 'Solo puede reseñar viajes completados en los que participó como pasajero.');
    END;
    v_zona := NVL(JSON_VALUE(consulta('ZONA_VIAJE', p_viaje => p_viaje), '$[0].zona_origen'), v_zona);
    v_id := pkg_mongo.insert_one('resenas', '{' ||
      '"id_viaje": ' || pkg_mongo.s(p_viaje) || ', ' ||
      '"conductor": {"documento": ' || pkg_mongo.s(v_cond) || ', "nombre": ' || pkg_mongo.s(nombre(v_cond)) ||
                  ', "universidad": ' || pkg_mongo.s(v_univ) || '}, ' ||
      '"pasajero": {"documento": ' || pkg_mongo.s(v_pas) || ', "nombre": ' || pkg_mongo.s(nombre(v_pas)) || '}, ' ||
      '"zona_origen": ' || pkg_mongo.s(v_zona) || ', ' ||
      '"calificacion": ' || TO_CHAR(TRUNC(p_calif)) || ', ' ||
      '"comentario": ' || pkg_mongo.s(TRIM(p_comentario)) || ', ' ||
      '"fecha_creacion": ' || pkg_mongo.ahora || ', "estado": "publicada", "votos_utiles": 0}');
    refrescar(v_cond, v_pas);
  END;

  -- RF2: editable mientras no haya sido eliminada
  PROCEDURE editar_resena(p_usuario IN VARCHAR2, p_id IN VARCHAR2, p_calif IN NUMBER, p_comentario IN VARCHAR2) IS
  BEGIN
    validar_calif(p_calif);
    IF TRIM(p_comentario) IS NULL THEN RAISE_APPLICATION_ERROR(-20202, 'El comentario no puede quedar vacío.'); END IF;
    IF pkg_mongo.update_one('resenas', filtro_id(p_id, 'pasajero.documento', fn_documento(p_usuario)),
         '{"$set": {"calificacion": ' || TO_CHAR(TRUNC(p_calif)) || ', "comentario": ' || pkg_mongo.s(TRIM(p_comentario)) ||
         ', "fecha_edicion": ' || pkg_mongo.ahora || '}}') = 0 THEN
      RAISE_APPLICATION_ERROR(-20204, 'La reseña no existe, no es suya o ya fue eliminada.');
    END IF;
    refrescar(conductor_de(p_id), NULL);
  END;

  -- RF3: el pasajero elimina su propia resena
  PROCEDURE eliminar_resena_pasajero(p_usuario IN VARCHAR2, p_id IN VARCHAR2) IS
    v_pas VARCHAR2(20) := fn_documento(p_usuario);
  BEGIN
    IF pkg_mongo.update_one('resenas', filtro_id(p_id, 'pasajero.documento', v_pas),
         '{"$set": {"estado": "eliminada", "eliminacion": {"por": "pasajero", "fecha": ' || pkg_mongo.ahora || '}}}') = 0 THEN
      RAISE_APPLICATION_ERROR(-20204, 'La reseña no existe, no es suya o ya fue eliminada.');
    END IF;
    refrescar(conductor_de(p_id), v_pas);
  END;

  -- RF6: p_viaje_pasajero = 'id_viaje|documento_pasajero'
  PROCEDURE calificar_pasajero(p_usuario IN VARCHAR2, p_viaje_pasajero IN VARCHAR2, p_calif IN NUMBER, p_comentario IN VARCHAR2) IS
    v_cond VARCHAR2(20) := fn_documento(p_usuario);
    v_viaje VARCHAR2(30) := SUBSTR(p_viaje_pasajero, 1, INSTR(p_viaje_pasajero, '|') - 1);
    v_pas VARCHAR2(20) := SUBSTR(p_viaje_pasajero, INSTR(p_viaje_pasajero, '|') + 1);
    v_n NUMBER; v_id VARCHAR2(30);
  BEGIN
    validar_calif(p_calif);
    IF LENGTH(p_comentario) > 300 THEN RAISE_APPLICATION_ERROR(-20205, 'El comentario debe ser breve (máx. 300).'); END IF;
    SELECT COUNT(*) INTO v_n
      FROM viaje v JOIN vehiculo ve ON ve.placa = v.placa
      JOIN parada p ON p.id_viaje = v.id_viaje JOIN solicitud s ON s.id_parada = p.id_parada
     WHERE v.id_viaje = v_viaje AND v.estado = 'COMPLETADO' AND ve.documento_identidad = v_cond
       AND s.documento_identidad = v_pas AND s.estado = 'ACEPTADA';
    IF v_n = 0 THEN
      RAISE_APPLICATION_ERROR(-20206, 'Solo puede calificar pasajeros de sus viajes completados.');
    END IF;
    v_id := pkg_mongo.insert_one('calificaciones_pasajero', '{' ||
      '"id_viaje": ' || pkg_mongo.s(v_viaje) || ', ' ||
      '"conductor": {"documento": ' || pkg_mongo.s(v_cond) || ', "nombre": ' || pkg_mongo.s(nombre(v_cond)) || '}, ' ||
      '"pasajero": {"documento": ' || pkg_mongo.s(v_pas) || ', "nombre": ' || pkg_mongo.s(nombre(v_pas)) || '}, ' ||
      '"calificacion": ' || TO_CHAR(TRUNC(p_calif)) ||
      CASE WHEN TRIM(p_comentario) IS NOT NULL THEN ', "comentario": ' || pkg_mongo.s(TRIM(p_comentario)) END ||
      ', "fecha_creacion": ' || pkg_mongo.ahora || '}');
    refrescar(NULL, v_pas);
  END;

  -- RF7: agregar o editar la respuesta publica
  PROCEDURE responder_resena(p_usuario IN VARCHAR2, p_id IN VARCHAR2, p_texto IN VARCHAR2) IS
    v_cond VARCHAR2(20) := fn_documento(p_usuario);
  BEGIN
    IF TRIM(p_texto) IS NULL THEN RAISE_APPLICATION_ERROR(-20207, 'Escriba el texto de la respuesta.'); END IF;
    IF pkg_mongo.update_one('resenas', filtro_id(p_id, 'conductor.documento', v_cond),
         '[{"$set": {"respuesta": {"texto": ' || pkg_mongo.s(TRIM(p_texto)) || ', ' ||
         '"fecha_creacion": {"$ifNull": ["$respuesta.fecha_creacion", "$$NOW"]}, ' ||
         '"fecha_edicion": {"$cond": [{"$ifNull": ["$respuesta", false]}, "$$NOW", "$$REMOVE"]}}}}]') = 0 THEN
      RAISE_APPLICATION_ERROR(-20208, 'La reseña no existe, no es de su perfil o fue eliminada.');
    END IF;
    refrescar(v_cond, NULL);
  END;

  -- RF8: el conductor elimina una resena que viola las politicas (queda la marca de tiempo)
  PROCEDURE eliminar_resena_conductor(p_usuario IN VARCHAR2, p_id IN VARCHAR2, p_motivo IN VARCHAR2) IS
    v_cond VARCHAR2(20) := fn_documento(p_usuario);
  BEGIN
    IF pkg_mongo.update_one('resenas', filtro_id(p_id, 'conductor.documento', v_cond),
         '{"$set": {"estado": "eliminada", "eliminacion": {"por": "conductor", "fecha": ' || pkg_mongo.ahora ||
         ', "motivo": ' || pkg_mongo.s(NVL(TRIM(p_motivo), 'Viola las políticas de convivencia digital')) || '}}}') = 0 THEN
      RAISE_APPLICATION_ERROR(-20208, 'La reseña no existe, no es de su perfil o ya fue eliminada.');
    END IF;
    refrescar(v_cond, NULL);
  END;

  PROCEDURE destacar_resena(p_usuario IN VARCHAR2, p_id IN VARCHAR2) IS
  BEGIN
    IF pkg_mongo.update_one('resenas', filtro_id(p_id, 'conductor.documento', fn_documento(p_usuario)),
         '{"$set": {"estado": "destacada"}}') = 0 THEN
      RAISE_APPLICATION_ERROR(-20208, 'La reseña no existe, no es de su perfil o fue eliminada.');
    END IF;
  END;
END pkg_resenas;
/
SELECT object_name, object_type, status FROM user_objects WHERE object_name IN ('PKG_MONGO', 'PKG_RESENAS');
"""

if __name__ == "__main__":
    main()
