-- =====================================================================
-- Wheels Alpes - objetos de base de datos que usa la app APEX (Entrega 2 + 3)
-- Ejecutar en APEX > SQL Workshop > SQL Scripts ANTES de DATOS.sql.
-- Re-ejecutable: los ALTER/CREATE ignoran "ya existe".
-- =====================================================================

-- ---------- columnas y tablas de soporte --------------------------------
BEGIN EXECUTE IMMEDIATE 'ALTER TABLE estudiante ADD (contrasena VARCHAR2(100) DEFAULT ''wheels123'')';
EXCEPTION WHEN OTHERS THEN IF SQLCODE <> -1430 THEN RAISE; END IF; END;
/
BEGIN EXECUTE IMMEDIATE 'ALTER TABLE viaje ADD (duracion_minutos NUMBER(4))';
EXCEPTION WHEN OTHERS THEN IF SQLCODE <> -1430 THEN RAISE; END IF; END;
/
BEGIN EXECUTE IMMEDIATE 'CREATE TABLE administrador_wheels (
    correo      VARCHAR2(100) PRIMARY KEY,
    contrasena  VARCHAR2(100) NOT NULL)';
EXCEPTION WHEN OTHERS THEN IF SQLCODE <> -955 THEN RAISE; END IF; END;
/
BEGIN EXECUTE IMMEDIATE 'CREATE TABLE config_wheels (
    clave  VARCHAR2(50) PRIMARY KEY,
    valor  VARCHAR2(4000))';
EXCEPTION WHEN OTHERS THEN IF SQLCODE <> -955 THEN RAISE; END IF; END;
/
BEGIN EXECUTE IMMEDIATE 'CREATE SEQUENCE seq_wheels START WITH 5000';
EXCEPTION WHEN OTHERS THEN IF SQLCODE <> -955 THEN RAISE; END IF; END;
/
MERGE INTO administrador_wheels a USING (SELECT 'admin@wheelsalpes.co' correo FROM dual) s
ON (a.correo = s.correo) WHEN NOT MATCHED THEN INSERT (correo, contrasena) VALUES (s.correo, 'admin123');
COMMIT;

-- ---------- autenticacion y roles ----------------------------------------
CREATE OR REPLACE FUNCTION fn_documento(p_usuario IN VARCHAR2) RETURN VARCHAR2 IS
  v_doc estudiante.documento_identidad%TYPE;
BEGIN
  SELECT documento_identidad INTO v_doc FROM estudiante
   WHERE LOWER(correo_institucional) = LOWER(TRIM(p_usuario));
  RETURN v_doc;
EXCEPTION WHEN NO_DATA_FOUND THEN RETURN NULL;
END;
/
CREATE OR REPLACE FUNCTION fn_tiene_rol(p_usuario IN VARCHAR2, p_rol IN VARCHAR2) RETURN BOOLEAN IS
  v_n   NUMBER;
  v_doc VARCHAR2(20) := fn_documento(p_usuario);
BEGIN
  IF UPPER(p_rol) = 'ADMIN' THEN
    SELECT COUNT(*) INTO v_n FROM administrador_wheels WHERE LOWER(correo) = LOWER(TRIM(p_usuario));
  ELSIF UPPER(p_rol) = 'CONDUCTOR' THEN
    SELECT COUNT(*) INTO v_n FROM conductor WHERE documento_identidad = v_doc;
  ELSIF UPPER(p_rol) = 'PASAJERO' THEN
    SELECT COUNT(*) INTO v_n FROM pasajero WHERE documento_identidad = v_doc;
  ELSE
    v_n := 0;
  END IF;
  RETURN v_n > 0;
END;
/
CREATE OR REPLACE FUNCTION fn_login_wheels(p_username IN VARCHAR2, p_password IN VARCHAR2) RETURN BOOLEAN IS
  v_n NUMBER;
BEGIN
  SELECT COUNT(*) INTO v_n FROM (
    SELECT 1 FROM estudiante
     WHERE LOWER(correo_institucional) = LOWER(TRIM(p_username)) AND contrasena = p_password
    UNION ALL
    SELECT 1 FROM administrador_wheels
     WHERE LOWER(correo) = LOWER(TRIM(p_username)) AND contrasena = p_password);
  RETURN v_n > 0;
END;
/
CREATE OR REPLACE FUNCTION fn_sesion_wheels RETURN BOOLEAN IS
BEGIN
  -- Sentry: la sesion es valida si APEX ya tiene un usuario autenticado
  RETURN NVL(v('APP_USER'), 'nobody') <> 'nobody';
END;
/

-- ---------- procedimientos de la Entrega 2 -------------------------------
CREATE OR REPLACE PROCEDURE sp_registrar_vehiculo(
  p_usuario IN VARCHAR2, p_placa IN VARCHAR2, p_marca IN VARCHAR2, p_modelo IN VARCHAR2,
  p_anio IN NUMBER, p_color IN VARCHAR2, p_cupos IN NUMBER) IS
  v_doc VARCHAR2(20) := fn_documento(p_usuario);
BEGIN
  IF v_doc IS NULL OR NOT fn_tiene_rol(p_usuario, 'CONDUCTOR') THEN
    RAISE_APPLICATION_ERROR(-20010, 'Solo un conductor puede registrar vehículos.');
  END IF;
  IF p_cupos NOT BETWEEN 1 AND 8 THEN
    RAISE_APPLICATION_ERROR(-20011, 'Los cupos deben estar entre 1 y 8.');
  END IF;
  INSERT INTO vehiculo (placa, documento_identidad, marca, modelo, anio, color, cupos_totales)
  VALUES (UPPER(TRIM(p_placa)), v_doc, p_marca, p_modelo, p_anio, p_color, p_cupos);
EXCEPTION WHEN DUP_VAL_ON_INDEX THEN
  RAISE_APPLICATION_ERROR(-20012, 'Ya existe un vehículo con esa placa.');
END;
/
CREATE OR REPLACE PROCEDURE sp_publicar_viaje(
  p_usuario IN VARCHAR2, p_placa IN VARCHAR2, p_fecha IN DATE, p_hora IN NUMBER,
  p_origen IN VARCHAR2, p_tarifa IN NUMBER, p_direccion IN VARCHAR2, p_localidad IN VARCHAR2) IS
  v_cupos vehiculo.cupos_totales%TYPE;
  v_id    VARCHAR2(30) := 'V' || LPAD(seq_wheels.NEXTVAL, 5, '0');
BEGIN
  BEGIN
    SELECT cupos_totales INTO v_cupos FROM vehiculo
     WHERE placa = p_placa AND documento_identidad = fn_documento(p_usuario);
  EXCEPTION WHEN NO_DATA_FOUND THEN
    RAISE_APPLICATION_ERROR(-20020, 'El vehículo no pertenece al conductor.');
  END;
  IF p_fecha < TRUNC(SYSDATE) THEN
    RAISE_APPLICATION_ERROR(-20021, 'La fecha del viaje no puede estar en el pasado.');
  END IF;
  IF p_tarifa <= 0 THEN
    RAISE_APPLICATION_ERROR(-20022, 'La tarifa debe ser positiva.');
  END IF;
  INSERT INTO viaje (id_viaje, placa, hora_salida, punto_origen, tarifa, cupos_disponibles, estado, fecha)
  VALUES (v_id, p_placa, p_hora, p_origen, p_tarifa, v_cupos, 'PROGRAMADO', p_fecha);
  IF p_direccion IS NOT NULL THEN
    INSERT INTO parada (id_parada, id_viaje, direccion, localidad)
    VALUES ('P' || LPAD(seq_wheels.NEXTVAL, 5, '0'), v_id, p_direccion, NVL(p_localidad, 'Sin localidad'));
  END IF;
END;
/
CREATE OR REPLACE PROCEDURE sp_responder_solicitud(
  p_usuario IN VARCHAR2, p_solicitud IN VARCHAR2, p_accion IN VARCHAR2) IS
  v_viaje viaje.id_viaje%TYPE; v_cupos NUMBER; v_estado solicitud.estado%TYPE;
BEGIN
  SELECT v.id_viaje, v.cupos_disponibles, s.estado INTO v_viaje, v_cupos, v_estado
    FROM solicitud s JOIN parada p ON p.id_parada = s.id_parada
    JOIN viaje v ON v.id_viaje = p.id_viaje JOIN vehiculo ve ON ve.placa = v.placa
   WHERE s.id_solicitud = p_solicitud AND ve.documento_identidad = fn_documento(p_usuario)
   FOR UPDATE OF v.cupos_disponibles;
  IF v_estado <> 'PENDIENTE' THEN
    RAISE_APPLICATION_ERROR(-20030, 'La solicitud ya fue respondida.');
  END IF;
  IF p_accion = 'ACEPTAR' THEN
    IF v_cupos <= 0 THEN RAISE_APPLICATION_ERROR(-20031, 'El viaje no tiene cupos disponibles.'); END IF;
    UPDATE solicitud SET estado = 'ACEPTADA' WHERE id_solicitud = p_solicitud;
    UPDATE viaje SET cupos_disponibles = cupos_disponibles - 1 WHERE id_viaje = v_viaje;
  ELSE
    UPDATE solicitud SET estado = 'RECHAZADA' WHERE id_solicitud = p_solicitud;
  END IF;
EXCEPTION WHEN NO_DATA_FOUND THEN
  RAISE_APPLICATION_ERROR(-20032, 'La solicitud no existe o no pertenece a sus viajes.');
END;
/
CREATE OR REPLACE PROCEDURE sp_actualizar_estado_viaje(
  p_usuario IN VARCHAR2, p_viaje IN VARCHAR2, p_estado IN VARCHAR2) IS
  v_estado viaje.estado%TYPE; v_salida DATE;
BEGIN
  SELECT v.estado, v.fecha + NUMTODSINTERVAL(TRUNC(v.hora_salida / 100), 'HOUR')
                           + NUMTODSINTERVAL(MOD(v.hora_salida, 100), 'MINUTE')
    INTO v_estado, v_salida
    FROM viaje v JOIN vehiculo ve ON ve.placa = v.placa
   WHERE v.id_viaje = p_viaje AND ve.documento_identidad = fn_documento(p_usuario);
  IF v_estado IN ('COMPLETADO', 'CANCELADO') THEN
    RAISE_APPLICATION_ERROR(-20040, 'No se puede modificar un viaje completado o cancelado.');
  ELSIF p_estado = 'EN CURSO' AND v_estado <> 'PROGRAMADO' THEN
    RAISE_APPLICATION_ERROR(-20041, 'Solo un viaje programado puede pasar a en curso.');
  ELSIF p_estado = 'COMPLETADO' AND v_estado <> 'EN CURSO' THEN
    RAISE_APPLICATION_ERROR(-20042, 'Solo un viaje en curso puede completarse.');
  ELSIF p_estado = 'CANCELADO' AND SYSDATE > v_salida - INTERVAL '2' HOUR THEN
    RAISE_APPLICATION_ERROR(-20043, 'Solo se puede cancelar con dos horas de anticipación.');
  END IF;
  UPDATE viaje SET estado = p_estado WHERE id_viaje = p_viaje;
EXCEPTION WHEN NO_DATA_FOUND THEN
  RAISE_APPLICATION_ERROR(-20044, 'El viaje no existe o no le pertenece.');
END;
/
CREATE OR REPLACE PROCEDURE sp_actualizar_datos_pasajero(
  p_usuario IN VARCHAR2, p_nombres IN VARCHAR2, p_apellidos IN VARCHAR2, p_universidad IN VARCHAR2,
  p_programa IN VARCHAR2, p_correo IN VARCHAR2, p_celular IN VARCHAR2) IS
BEGIN
  UPDATE estudiante
     SET nombres = NVL(p_nombres, nombres), apellidos = NVL(p_apellidos, apellidos),
         universidad = NVL(p_universidad, universidad), programa = NVL(p_programa, programa),
         correo_institucional = NVL(LOWER(TRIM(p_correo)), correo_institucional),
         celular = NVL(p_celular, celular)
   WHERE documento_identidad = fn_documento(p_usuario);
  IF SQL%ROWCOUNT = 0 THEN RAISE_APPLICATION_ERROR(-20050, 'Usuario no encontrado.'); END IF;
END;
/
CREATE OR REPLACE PROCEDURE sp_solicitar_cupo(
  p_usuario IN VARCHAR2, p_viaje IN VARCHAR2, p_direccion IN VARCHAR2, p_localidad IN VARCHAR2) IS
  v_doc VARCHAR2(20) := fn_documento(p_usuario);
  v_tarifa NUMBER; v_cupos NUMBER; v_estado VARCHAR2(20); v_factor NUMBER := 1; v_n NUMBER;
  v_parada VARCHAR2(30) := 'P' || LPAD(seq_wheels.NEXTVAL, 5, '0');
BEGIN
  SELECT tarifa, cupos_disponibles, estado INTO v_tarifa, v_cupos, v_estado FROM viaje WHERE id_viaje = p_viaje;
  IF v_estado <> 'PROGRAMADO' OR v_cupos <= 0 THEN
    RAISE_APPLICATION_ERROR(-20060, 'El viaje no está disponible.');
  END IF;
  SELECT COUNT(*) INTO v_n FROM solicitud s JOIN parada p ON p.id_parada = s.id_parada
   WHERE p.id_viaje = p_viaje AND s.documento_identidad = v_doc AND s.estado IN ('PENDIENTE', 'ACEPTADA');
  IF v_n > 0 THEN RAISE_APPLICATION_ERROR(-20061, 'Ya tiene una solicitud activa en este viaje.'); END IF;
  BEGIN
    EXECUTE IMMEDIATE 'SELECT factor_tarifa FROM zonatarifa WHERE localidad = :1' INTO v_factor USING p_localidad;
  EXCEPTION WHEN OTHERS THEN v_factor := 1;
  END;
  INSERT INTO parada (id_parada, id_viaje, direccion, localidad) VALUES (v_parada, p_viaje, p_direccion, p_localidad);
  INSERT INTO solicitud (id_solicitud, documento_identidad, id_parada, estado, costo_calculado, fecha_solicitud)
  VALUES ('S' || LPAD(seq_wheels.NEXTVAL, 5, '0'), v_doc, v_parada, 'PENDIENTE', v_tarifa * NVL(v_factor, 1), SYSDATE);
EXCEPTION WHEN NO_DATA_FOUND THEN
  RAISE_APPLICATION_ERROR(-20062, 'El viaje no existe.');
END;
/
CREATE OR REPLACE PROCEDURE sp_cancelar_solicitud(p_usuario IN VARCHAR2, p_solicitud IN VARCHAR2) IS
  v_viaje VARCHAR2(30); v_estado VARCHAR2(20); v_salida DATE;
BEGIN
  SELECT v.id_viaje, s.estado, v.fecha + NUMTODSINTERVAL(TRUNC(v.hora_salida / 100), 'HOUR')
                                       + NUMTODSINTERVAL(MOD(v.hora_salida, 100), 'MINUTE')
    INTO v_viaje, v_estado, v_salida
    FROM solicitud s JOIN parada p ON p.id_parada = s.id_parada JOIN viaje v ON v.id_viaje = p.id_viaje
   WHERE s.id_solicitud = p_solicitud AND s.documento_identidad = fn_documento(p_usuario);
  IF SYSDATE > v_salida - INTERVAL '2' HOUR THEN
    RAISE_APPLICATION_ERROR(-20070, 'Solo se puede cancelar con dos horas de anticipación.');
  END IF;
  UPDATE solicitud SET estado = 'CANCELADA' WHERE id_solicitud = p_solicitud;
  IF v_estado = 'ACEPTADA' THEN
    UPDATE viaje SET cupos_disponibles = cupos_disponibles + 1 WHERE id_viaje = v_viaje;
  END IF;
EXCEPTION WHEN NO_DATA_FOUND THEN
  RAISE_APPLICATION_ERROR(-20071, 'La solicitud no existe o no le pertenece.');
END;
/
SELECT object_name, status FROM user_objects
 WHERE object_name LIKE 'FN\_%' ESCAPE '\' OR object_name LIKE 'SP\_%' ESCAPE '\' ORDER BY 1;
