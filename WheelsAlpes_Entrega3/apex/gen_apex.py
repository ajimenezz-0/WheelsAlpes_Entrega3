"""
Agrega las paginas de la Entrega 3 (modulo de resenas, MongoDB) a la exportacion APEX de la
Entrega 2 (appWheels.sql) y escribe apex/appWheels_entrega3.sql listo para importar.

Uso: python gen_apex.py "<ruta a appWheels.sql>"
Las paginas se definen abajo (PAGINAS) y se traducen a llamadas wwv_flow_imp_page.* con los
mismos templates del tema que ya usa la app.
"""
import sys, re, pathlib

BASE = pathlib.Path(__file__).resolve().parent
T_PAGE, T_REGION, T_ROW, T_BUTTON, T_FIELD = 4073832297226169690, 4073835273271169698, 2540130677583398057, 4073839297780169708, 1610598304472262251
_id = [995000000000000000]


def nid():
    _id[0] += 1
    return _id[0]


def lit(s):
    """Texto -> literal PL/SQL de una o varias lineas (formato de las exportaciones)."""
    def one(line):
        esc = line.replace("'", "''")
        if any(ord(ch) > 127 for ch in esc):
            esc = "".join(ch if ord(ch) < 128 else "\\%04X" % ord(ch) for ch in esc)
            return f"unistr('{esc}')"
        return f"'{esc}'"
    lines = s.split("\n")
    if len(lines) == 1 and len(s) < 200:
        return one(s)
    return "wwv_flow_string.join(wwv_flow_t_varchar2(\n" + ",\n".join(one(l) for l in lines) + "))"


def jt(clave, cols, path="$[*]", **args):
    params = ", ".join(f"p_{k}=>{v}" for k, v in args.items())
    params = (", " + params) if params else ""
    cols_sql = ",\n    ".join(f"{a} {t} PATH '$.{p}'" for a, t, p in cols)
    return f"JSON_TABLE(pkg_resenas.consulta('{clave}'{params}), '{path}'\n  COLUMNS (\n    {cols_sql}))"


ESTRELLAS = "RPAD('★', calificacion, '★') AS estrellas"
COLS_RESENA = [("id", "VARCHAR2(30)", "_id"), ("id_viaje", "VARCHAR2(30)", "id_viaje"), ("fecha", "VARCHAR2(30)", "fecha"),
               ("calificacion", "NUMBER", "calificacion"), ("comentario", "VARCHAR2(1000)", "comentario"),
               ("estado", "VARCHAR2(20)", "estado"), ("votos_utiles", "NUMBER", "votos_utiles"),
               ("conductor", "VARCHAR2(201)", "conductor"), ("pasajero", "VARCHAR2(201)", "pasajero"),
               ("respuesta", "VARCHAR2(1000)", "respuesta"), ("respondida", "VARCHAR2(2)", "respondida"),
               ("eliminada_por", "VARCHAR2(20)", "eliminada_por")]
LOV_CALIF = "SELECT LEVEL || ' estrella(s)' AS d, LEVEL AS r FROM dual CONNECT BY LEVEL <= 5 ORDER BY 2 DESC"
LOV_CONDUCTORES = ("SELECT e.nombres || ' ' || e.apellidos || ' (' || e.universidad || ')' AS d, c.documento_identidad AS r\n"
                   "FROM conductor c JOIN estudiante e ON e.documento_identidad = c.documento_identidad\nORDER BY 1")
FECHA = "SUBSTR(REPLACE(fecha, 'T', ' '), 1, 16) AS fecha"


def intro(rf, texto):
    return (f'<p style="margin:0 0 16px 0; color:#4A5A6A;">{rf} - Módulo de reseñas (MongoDB).</p>\n'
            '<div style="background:#FFFFFF; border:1px solid #D6E0EA; border-left:4px solid #1B4F72; border-radius:8px; padding:16px;">\n'
            f'<p style="margin:0; color:#1B2A3A; font-size:0.95rem;">{texto}</p>\n</div>')


def pipeline_region(clave):
    return dict(nombre="Sentencia MongoDB (aggregate)",
                sql=f"SELECT pkg_resenas.pipeline_texto('{clave}') AS pipeline FROM dual",
                cols=[("PIPELINE", "Pipeline ejecutado en la API puente (los @X@ se reemplazan por los filtros)")], filas=1)


PAGINAS = [
    dict(id=40, nombre="E3 RF1 - Crear reseña", rol="PASAJERO", icono="fa-star-o",
         intro=intro("RF1", "Califique de 1 a 5 estrellas y comente un viaje completado en el que participó. Solo aparecen los viajes que aún no ha reseñado."),
         items=[dict(n="VIAJE", p="Viaje completado", t="select", lov=(
             "SELECT v.id_viaje || ' - ' || TO_CHAR(v.fecha, 'YYYY-MM-DD') || ' - ' || ec.nombres || ' ' || ec.apellidos AS d,\n"
             "       v.id_viaje AS r\nFROM viaje v\nJOIN vehiculo ve ON ve.placa = v.placa\n"
             "JOIN estudiante ec ON ec.documento_identidad = ve.documento_identidad\n"
             "JOIN parada p ON p.id_viaje = v.id_viaje\nJOIN solicitud s ON s.id_parada = p.id_parada\n"
             "WHERE v.estado = 'COMPLETADO' AND s.estado = 'ACEPTADA'\n  AND s.documento_identidad = fn_documento(:APP_USER)\n"
             "  AND v.id_viaje NOT IN (SELECT id_viaje FROM " + jt("RF1_HECHAS", [("id_viaje", "VARCHAR2(30)", "id_viaje")], pas="fn_documento(:APP_USER)") + ")\n"
             "ORDER BY v.fecha DESC")),
                dict(n="CALIF", p="Calificación", t="select", lov=LOV_CALIF),
                dict(n="COMENTARIO", p="Comentario", t="textarea")],
         botones=[("PUBLICAR", "Publicar reseña")],
         procesos=[("PUBLICAR", "pkg_resenas.crear_resena(:APP_USER, :P40_VIAJE, :P40_CALIF, :P40_COMENTARIO);",
                    "Reseña publicada en el perfil del conductor.")]),
    dict(id=41, nombre="E3 RF2-RF3-RF5 - Mis reseñas", rol="PASAJERO", icono="fa-comments-o",
         intro=intro("RF2, RF3 y RF5", "Historial de las reseñas que ha escrito (estado, calificación y si el conductor respondió). Seleccione una reseña para editarla o eliminarla."),
         items=[dict(n="RESENA", p="Reseña", t="select", lov=(
             "SELECT SUBSTR(fecha, 1, 10) || ' - ' || conductor || ' - ' || calificacion || '★' AS d, id AS r\nFROM "
             + jt("RF5", COLS_RESENA, pas="fn_documento(:APP_USER)") + "\nWHERE estado <> 'eliminada'")),
                dict(n="CALIF", p="Nueva calificación", t="select", lov=LOV_CALIF),
                dict(n="COMENTARIO", p="Nuevo comentario", t="textarea")],
         botones=[("EDITAR", "Editar (RF2)"), ("ELIMINAR", "Eliminar (RF3)")],
         procesos=[("EDITAR", "pkg_resenas.editar_resena(:APP_USER, :P41_RESENA, :P41_CALIF, :P41_COMENTARIO);", "Reseña actualizada."),
                   ("ELIMINAR", "pkg_resenas.eliminar_resena_pasajero(:APP_USER, :P41_RESENA);", "Reseña eliminada del perfil del conductor.")],
         reportes=[dict(nombre="RF5 - Historial de reseñas escritas", filas=10,
                        sql=f"SELECT {FECHA}, conductor, id_viaje, {ESTRELLAS}, comentario, estado, respondida, respuesta\nFROM "
                            + jt("RF5", COLS_RESENA, pas="fn_documento(:APP_USER)"),
                        cols=[("FECHA", "Fecha"), ("CONDUCTOR", "Conductor"), ("ID_VIAJE", "Viaje"), ("ESTRELLAS", "Calificación"),
                              ("COMENTARIO", "Comentario"), ("ESTADO", "Estado"), ("RESPONDIDA", "¿Respuesta?"), ("RESPUESTA", "Respuesta del conductor")])]),
    dict(id=42, nombre="E3 RF4 - Reseñas de un conductor", rol=None, icono="fa-users",
         intro=intro("RF4", "Perfil público (no requiere cuenta): reseñas publicadas de un conductor, ordenadas por fecha o por utilidad y paginadas de 5 en 5."),
         items=[dict(n="CONDUCTOR", p="Conductor", t="select", lov=LOV_CONDUCTORES),
                dict(n="ORDEN", p="Ordenar por", t="select", nulo=False,
                     lov="SELECT 'Fecha (más recientes)' AS d, 'FECHA' AS r FROM dual UNION ALL SELECT 'Utilidad (más votadas)', 'UTIL' FROM dual")],
         botones=[("VER", "Ver reseñas")], procesos=[],
         reportes=[dict(nombre="Reputación", filas=1,
                        sql="SELECT promedio, total\nFROM " + jt("RF4_RESUMEN", [("promedio", "NUMBER", "promedio"), ("total", "NUMBER", "total")], cond=":P42_CONDUCTOR"),
                        cols=[("PROMEDIO", "Calificación promedio"), ("TOTAL", "Reseñas publicadas")]),
                   dict(nombre="Reseñas publicadas", filas=5,
                        sql=f"SELECT {FECHA}, pasajero, {ESTRELLAS}, comentario, respuesta, votos_utiles\nFROM "
                            + jt("RF4", COLS_RESENA, cond=":P42_CONDUCTOR").replace("consulta('RF4'", "consulta(CASE :P42_ORDEN WHEN 'UTIL' THEN 'RF4_UTIL' ELSE 'RF4_FECHA' END"),
                        cols=[("FECHA", "Fecha"), ("PASAJERO", "Pasajero"), ("ESTRELLAS", "Calificación"), ("COMENTARIO", "Comentario"),
                              ("RESPUESTA", "Respuesta del conductor"), ("VOTOS_UTILES", "Votos útiles")])]),
    dict(id=43, nombre="E3 RF6 - Calificar pasajero", rol="CONDUCTOR", icono="fa-user-plus",
         intro=intro("RF6", "Califique de 1 a 5 estrellas a un pasajero de un viaje completado. El comentario es opcional. Solo aparecen pasajeros aún no calificados en ese viaje."),
         items=[dict(n="VIAJE_PASAJERO", p="Viaje y pasajero", t="select", lov=(
             "SELECT v.id_viaje || ' (' || TO_CHAR(v.fecha, 'YYYY-MM-DD') || ') - ' || e.nombres || ' ' || e.apellidos AS d,\n"
             "       v.id_viaje || '|' || s.documento_identidad AS r\nFROM viaje v\nJOIN vehiculo ve ON ve.placa = v.placa\n"
             "JOIN parada p ON p.id_viaje = v.id_viaje\nJOIN solicitud s ON s.id_parada = p.id_parada\n"
             "JOIN estudiante e ON e.documento_identidad = s.documento_identidad\n"
             "WHERE v.estado = 'COMPLETADO' AND s.estado = 'ACEPTADA'\n  AND ve.documento_identidad = fn_documento(:APP_USER)\n"
             "  AND v.id_viaje || '|' || s.documento_identidad NOT IN (\n      SELECT id_viaje || '|' || pasajero FROM "
             + jt("RF6_HECHAS", [("id_viaje", "VARCHAR2(30)", "id_viaje"), ("pasajero", "VARCHAR2(20)", "pasajero")], cond="fn_documento(:APP_USER)")
             + ")\nORDER BY v.fecha DESC")),
                dict(n="CALIF", p="Calificación", t="select", lov=LOV_CALIF),
                dict(n="COMENTARIO", p="Comentario breve (opcional)", t="text")],
         botones=[("CALIFICAR", "Registrar calificación")],
         procesos=[("CALIFICAR", "pkg_resenas.calificar_pasajero(:APP_USER, :P43_VIAJE_PASAJERO, :P43_CALIF, :P43_COMENTARIO);",
                    "Calificación registrada en el perfil del pasajero.")]),
    dict(id=44, nombre="E3 RF7-RF8-RF9 - Reseñas recibidas", rol="CONDUCTOR", icono="fa-reply",
         intro=intro("RF7, RF8 y RF9", "Reseñas recibidas con su estado (publicada, eliminada, destacada), calificación y si ya respondió. Seleccione una para responderla, eliminarla o destacarla."),
         items=[dict(n="ORDEN", p="Ordenar por", t="select", nulo=False,
                     lov="SELECT 'Fecha' AS d, 'FECHA' AS r FROM dual UNION ALL SELECT 'Calificación', 'CALIF' FROM dual"),
                dict(n="RESENA", p="Reseña", t="select", lov=(
                    "SELECT SUBSTR(fecha, 1, 10) || ' - ' || pasajero || ' - ' || calificacion || '★ - ' || SUBSTR(comentario, 1, 40) AS d, id AS r\nFROM "
                    + jt("RF9_FECHA", COLS_RESENA, cond="fn_documento(:APP_USER)") + "\nWHERE estado <> 'eliminada'")),
                dict(n="RESPUESTA", p="Respuesta pública (RF7)", t="textarea"),
                dict(n="MOTIVO", p="Motivo de eliminación (RF8)", t="text")],
         botones=[("ORDENAR", "Ordenar"), ("RESPONDER", "Responder (RF7)"), ("ELIMINAR", "Eliminar (RF8)"), ("DESTACAR", "Destacar")],
         procesos=[("RESPONDER", "pkg_resenas.responder_resena(:APP_USER, :P44_RESENA, :P44_RESPUESTA);", "Respuesta publicada."),
                   ("ELIMINAR", "pkg_resenas.eliminar_resena_conductor(:APP_USER, :P44_RESENA, :P44_MOTIVO);", "Reseña eliminada (queda registrada con fecha y hora)."),
                   ("DESTACAR", "pkg_resenas.destacar_resena(:APP_USER, :P44_RESENA);", "Reseña destacada.")],
         reportes=[dict(nombre="RF9 - Reseñas recibidas", filas=10,
                        sql=f"SELECT {FECHA}, pasajero, id_viaje, {ESTRELLAS}, calificacion, comentario, estado, respondida, respuesta, eliminada_por\nFROM "
                            + jt("RF9", COLS_RESENA, cond="fn_documento(:APP_USER)").replace("consulta('RF9'", "consulta(CASE :P44_ORDEN WHEN 'CALIF' THEN 'RF9_CALIF' ELSE 'RF9_FECHA' END"),
                        cols=[("FECHA", "Fecha"), ("PASAJERO", "Pasajero"), ("ID_VIAJE", "Viaje"), ("ESTRELLAS", "Estrellas"), ("CALIFICACION", "Calificación"),
                              ("COMENTARIO", "Comentario"), ("ESTADO", "Estado"), ("RESPONDIDA", "¿Respondida?"), ("RESPUESTA", "Respuesta"), ("ELIMINADA_POR", "Eliminada por")])]),
    dict(id=45, nombre="E3 RFC1 - Top conductores por calificación", rol="ADMIN", icono="fa-trophy",
         intro=intro("RFC1", "Los 10 conductores con mejor calificación promedio en el período, con total de reseñas y viajes completados. Filtro opcional por zona de origen."),
         items=[dict(n="DESDE", p="Desde (YYYY-MM-DD)", t="text"), dict(n="HASTA", p="Hasta (YYYY-MM-DD)", t="text"),
                dict(n="ZONA", p="Zona de origen (opcional)", t="select", lov="SELECT DISTINCT localidad AS d, localidad AS r FROM parada ORDER BY 1")],
         botones=[("CONSULTAR", "Consultar")], procesos=[],
         reportes=[dict(nombre="Top 10 conductores", filas=10,
                        sql="SELECT ROWNUM AS puesto, t.*\nFROM " + jt("RFC1", [("documento", "VARCHAR2(20)", "documento"), ("nombre", "VARCHAR2(201)", "nombre"),
                            ("calificacion_promedio", "NUMBER", "calificacion_promedio"), ("total_resenas", "NUMBER", "total_resenas"),
                            ("viajes_completados", "NUMBER", "viajes_completados")], desde=":P45_DESDE", hasta=":P45_HASTA", zona=":P45_ZONA") + " t",
                        cols=[("PUESTO", "#"), ("DOCUMENTO", "Documento"), ("NOMBRE", "Conductor"), ("CALIFICACION_PROMEDIO", "Calificación promedio"),
                              ("TOTAL_RESENAS", "Total reseñas"), ("VIAJES_COMPLETADOS", "Viajes completados")]),
                   pipeline_region("RFC1")]),
    dict(id=46, nombre="E3 RFC2 - Evolución de la reputación", rol="ADMIN", icono="fa-line-chart",
         intro=intro("RFC2", "Calificación promedio mes a mes de un conductor durante un año, con la variación frente al mes anterior para ver tendencias."),
         items=[dict(n="CONDUCTOR", p="Conductor", t="select", lov=LOV_CONDUCTORES), dict(n="ANIO", p="Año (YYYY)", t="text")],
         botones=[("CONSULTAR", "Consultar")], procesos=[],
         reportes=[dict(nombre="Promedio mensual", filas=12,
                        sql="SELECT mes, resenas, promedio, variacion, tendencia\nFROM " + jt("RFC2", [("mes", "NUMBER", "mes"), ("resenas", "NUMBER", "resenas"),
                            ("promedio", "NUMBER", "promedio"), ("variacion", "NUMBER", "variacion"), ("tendencia", "VARCHAR2(10)", "tendencia")],
                            desde=":P46_ANIO", cond=":P46_CONDUCTOR"),
                        cols=[("MES", "Mes"), ("RESENAS", "Reseñas"), ("PROMEDIO", "Promedio"), ("VARIACION", "Variación"), ("TENDENCIA", "Tendencia")]),
                   pipeline_region("RFC2")]),
    dict(id=47, nombre="E3 RFC3 - Conductores por universidad", rol="ADMIN", icono="fa-university",
         intro=intro("RFC3", "Tabla comparativa de los conductores activos de una universidad: promedio, total de reseñas, % con respuesta y comparación con el promedio de su zona."),
         items=[dict(n="UNIVERSIDAD", p="Universidad", t="select",
                     lov="SELECT DISTINCT e.universidad AS d, e.universidad AS r FROM estudiante e JOIN conductor c ON c.documento_identidad = e.documento_identidad ORDER BY 1")],
         botones=[("CONSULTAR", "Consultar")], procesos=[],
         reportes=[dict(nombre="Comparativo", filas=50,
                        sql="SELECT documento, nombre, zona, calificacion_promedio, total_resenas, pct_respondidas, promedio_zonal,\n"
                            "       CASE debajo WHEN 'true' THEN 'SÍ' ELSE 'NO' END AS debajo_promedio_zonal\nFROM "
                            + jt("RFC3", [("documento", "VARCHAR2(20)", "documento"), ("nombre", "VARCHAR2(201)", "nombre"), ("zona", "VARCHAR2(50)", "zona"),
                                          ("calificacion_promedio", "NUMBER", "calificacion_promedio"), ("total_resenas", "NUMBER", "total_resenas"),
                                          ("pct_respondidas", "NUMBER", "pct_respondidas"), ("promedio_zonal", "NUMBER", "promedio_zonal"),
                                          ("debajo", "VARCHAR2(5)", "debajo_promedio_zonal")], univ=":P47_UNIVERSIDAD"),
                        cols=[("DOCUMENTO", "Documento"), ("NOMBRE", "Conductor"), ("ZONA", "Zona"), ("CALIFICACION_PROMEDIO", "Promedio"),
                              ("TOTAL_RESENAS", "Reseñas"), ("PCT_RESPONDIDAS", "% con respuesta"), ("PROMEDIO_ZONAL", "Promedio zonal"),
                              ("DEBAJO_PROMEDIO_ZONAL", "¿Debajo del promedio zonal?")]),
                   pipeline_region("RFC3")]),
    dict(id=48, nombre="E3 RFA1 - Tablero de reputación del conductor", rol="CONDUCTOR", icono="fa-dashboard",
         intro=intro("RFA1", "Indicadores de su reputación como conductor y su evolución mensual. Puede filtrar por rango de fechas."),
         items=[dict(n="DESDE", p="Desde (YYYY-MM-DD)", t="text"), dict(n="HASTA", p="Hasta (YYYY-MM-DD)", t="text")],
         botones=[("CONSULTAR", "Actualizar")], procesos=[],
         reportes=[dict(nombre="Indicadores", filas=1,
                        sql="SELECT calificacion_promedio, total_recibidas, pct_respondidas, eliminadas, destacadas\nFROM "
                            + jt("RFA1", [("calificacion_promedio", "NUMBER", "calificacion_promedio"), ("total_recibidas", "NUMBER", "total_recibidas"),
                                          ("pct_respondidas", "NUMBER", "pct_respondidas"), ("eliminadas", "NUMBER", "eliminadas"), ("destacadas", "NUMBER", "destacadas")],
                                 path="$[0].indicadores[*]", cond="fn_documento(:APP_USER)", desde=":P48_DESDE", hasta=":P48_HASTA"),
                        cols=[("CALIFICACION_PROMEDIO", "Calificación promedio"), ("TOTAL_RECIBIDAS", "Reseñas recibidas"),
                              ("PCT_RESPONDIDAS", "% respondidas"), ("ELIMINADAS", "Eliminadas"), ("DESTACADAS", "Destacadas")]),
                   dict(nombre="Evolución mensual", filas=24,
                        sql="SELECT mes, resenas, promedio\nFROM " + jt("RFA1", [("mes", "VARCHAR2(7)", "mes"), ("resenas", "NUMBER", "resenas"), ("promedio", "NUMBER", "promedio")],
                                                                      path="$[0].evolucion[*]", cond="fn_documento(:APP_USER)", desde=":P48_DESDE", hasta=":P48_HASTA"),
                        cols=[("MES", "Mes"), ("RESENAS", "Reseñas"), ("PROMEDIO", "Promedio")]),
                   pipeline_region("RFA1")]),
    dict(id=49, nombre="E3 RFA2 - Tablero de reputación del pasajero", rol="PASAJERO", icono="fa-id-card-o",
         intro=intro("RFA2", "Indicadores de su actividad en el módulo de reseñas: reseñas escritas, promedio otorgado, respuestas recibidas y calificación recibida de los conductores."),
         items=[dict(n="DESDE", p="Desde (YYYY-MM-DD)", t="text"), dict(n="HASTA", p="Hasta (YYYY-MM-DD)", t="text")],
         botones=[("CONSULTAR", "Actualizar")], procesos=[],
         reportes=[dict(nombre="Indicadores", filas=1,
                        sql="SELECT resenas_escritas, promedio_otorgado, resenas_con_respuesta, calificaciones_recibidas, promedio_recibido\nFROM "
                            + jt("RFA2", [("resenas_escritas", "NUMBER", "resenas_escritas"), ("promedio_otorgado", "NUMBER", "promedio_otorgado"),
                                          ("resenas_con_respuesta", "NUMBER", "resenas_con_respuesta"), ("calificaciones_recibidas", "NUMBER", "calificaciones_recibidas"),
                                          ("promedio_recibido", "NUMBER", "promedio_recibido")], pas="fn_documento(:APP_USER)", desde=":P49_DESDE", hasta=":P49_HASTA"),
                        cols=[("RESENAS_ESCRITAS", "Reseñas escritas"), ("PROMEDIO_OTORGADO", "Promedio otorgado"),
                              ("RESENAS_CON_RESPUESTA", "Con respuesta"), ("CALIFICACIONES_RECIBIDAS", "Calificaciones recibidas"),
                              ("PROMEDIO_RECIBIDO", "Promedio recibido")]),
                   pipeline_region("RFA2")]),
]


def pagina(pg):
    pid = pg["id"]
    out = [f"prompt --application/pages/page_{pid:05d}", "begin", "wwv_flow_imp_page.create_page(",
           f" p_id=>{pid}", f",p_name=>{lit(pg['nombre'])}",
           f",p_alias=>'E3-{pid}'", f",p_step_title=>{lit(pg['nombre'])}", ",p_autocomplete_on_off=>'OFF'",
           f",p_step_template=>{T_PAGE}", ",p_page_template_options=>'#DEFAULT#'"]
    if pg["rol"] is None:
        out.append(",p_page_is_public_y_n=>'Y'")
    out += [",p_protection_level=>'C'", ",p_page_component_map=>'03'", ");"]
    region = nid()
    out += ["wwv_flow_imp_page.create_page_plug(", f" p_id=>wwv_flow_imp.id({region})", f",p_plug_name=>{lit(pg['nombre'])}",
            ",p_region_template_options=>'#DEFAULT#'", f",p_plug_template=>{T_REGION}", ",p_plug_display_sequence=>10",
            ",p_plug_item_display_point=>'BELOW'", f",p_plug_source=>{lit(pg['intro'])}",
            ",p_attributes=>wwv_flow_t_plugin_attributes(wwv_flow_t_varchar2(", "  'expand_shortcuts', 'N',", "  'output_as', 'HTML')).to_clob", ");"]
    for i, it in enumerate(pg.get("items", [])):
        name = f"P{pid}_{it['n']}"
        out += ["wwv_flow_imp_page.create_page_item(", f" p_id=>wwv_flow_imp.id({nid()})", f",p_name=>'{name}'",
                f",p_item_sequence=>{(i + 1) * 10}", f",p_item_plug_id=>wwv_flow_imp.id({region})", f",p_prompt=>{lit(it['p'])}",
                ",p_source_type=>'ALWAYS_NULL'"]
        if it["t"] == "select":
            out += [",p_display_as=>'NATIVE_SELECT_LIST'", f",p_lov=>{lit(it['lov'])}"]
            if it.get("nulo", True):
                out += [",p_lov_display_null=>'YES'"]
            out += [",p_cHeight=>1", f",p_field_template=>{T_FIELD}", ",p_item_template_options=>'#DEFAULT#'",
                    ",p_attributes=>wwv_flow_t_plugin_attributes(wwv_flow_t_varchar2(", "  'page_action_on_selection', 'NONE')).to_clob"]
        elif it["t"] == "textarea":
            out += [",p_display_as=>'NATIVE_TEXTAREA'", ",p_cSize=>60", ",p_cMaxlength=>1000", ",p_cHeight=>4",
                    f",p_field_template=>{T_FIELD}", ",p_item_template_options=>'#DEFAULT#'",
                    ",p_attributes=>wwv_flow_t_plugin_attributes(wwv_flow_t_varchar2(", "  'auto_height', 'N',",
                    "  'character_counter', 'N',", "  'resizable', 'Y',", "  'trim_spaces', 'BOTH')).to_clob"]
        else:
            out += [",p_display_as=>'NATIVE_TEXT_FIELD'", ",p_cSize=>30", f",p_field_template=>{T_FIELD}", ",p_item_template_options=>'#DEFAULT#'",
                    ",p_attributes=>wwv_flow_t_plugin_attributes(wwv_flow_t_varchar2(", "  'disabled', 'N',",
                    "  'submit_when_enter_pressed', 'N',", "  'subtype', 'TEXT',", "  'trim_spaces', 'BOTH')).to_clob"]
        out.append(");")
    botones = {}
    for i, (bn, etiqueta) in enumerate(pg.get("botones", [])):
        botones[bn] = nid()
        out += ["wwv_flow_imp_page.create_page_button(", f" p_id=>wwv_flow_imp.id({botones[bn]})", f",p_button_sequence=>{(i + 1) * 10}",
                f",p_button_plug_id=>wwv_flow_imp.id({region})", f",p_button_name=>'{bn}'", ",p_show_as_disabled=>false",
                ",p_button_action=>'SUBMIT'", ",p_button_template_options=>'#DEFAULT#'", f",p_button_template_id=>{T_BUTTON}",
                f",p_button_image_alt=>{lit(etiqueta)}", ");"]
    for j, rep in enumerate(pg.get("reportes", [])):
        rid = nid()
        out += ["wwv_flow_imp_page.create_report_region(", f" p_id=>wwv_flow_imp.id({rid})", f",p_name=>{lit(rep['nombre'])}",
                f",p_template=>{T_REGION}", f",p_display_sequence=>{20 + j * 10}",
                ",p_region_template_options=>'#DEFAULT#:t-Region--scrollBody'",
                ",p_component_template_options=>'#DEFAULT#:t-Report--altRowsDefault:t-Report--rowHighlight'",
                ",p_source_type=>'NATIVE_SQL_REPORT'", ",p_query_type=>'SQL'", f",p_source=>{lit(rep['sql'])}",
                ",p_ajax_enabled=>'Y'", ",p_lazy_loading=>false", f",p_query_row_template=>{T_ROW}", f",p_query_num_rows=>{rep['filas']}",
                ",p_query_options=>'DERIVED_REPORT_COLUMNS'", ",p_query_no_data_found=>'Sin resultados. Ajuste los filtros y presione el botón.'".replace("ó", "o"),
                ",p_query_num_rows_type=>'NEXT_PREVIOUS_LINKS'", ",p_pagination_display_position=>'BOTTOM_RIGHT'",
                ",p_csv_output=>'N'", ",p_prn_output=>'N'", ",p_sort_null=>'L'", ",p_plug_query_strip_html=>'N'", ");"]
        for k, (alias, head) in enumerate(rep["cols"]):
            out += ["wwv_flow_imp_page.create_report_columns(", f" p_id=>wwv_flow_imp.id({nid()})", f",p_query_column_id=>{k + 1}",
                    f",p_column_alias=>'{alias}'", f",p_column_display_sequence=>{(k + 1) * 10}", f",p_column_heading=>{lit(head)}",
                    ",p_heading_alignment=>'LEFT'", ",p_derived_column=>'N'", ",p_include_in_export=>'Y'", ");"]
    seq = 10
    if pg["rol"]:
        out += ["wwv_flow_imp_page.create_page_process(", f" p_id=>wwv_flow_imp.id({nid()})", ",p_process_sequence=>1",
                ",p_process_point=>'BEFORE_HEADER'", ",p_process_type=>'NATIVE_PLSQL'", f",p_process_name=>'Validar rol {pg['rol'].lower()} (pagina {pid})'",
                f",p_process_sql_clob=>{lit(chr(10).join(['BEGIN', f'  IF NOT fn_tiene_rol(:APP_USER, {chr(39)}{pg[chr(114)+chr(111)+chr(108)]}{chr(39)}) THEN', '    RAISE_APPLICATION_ERROR(-20403, ' + chr(39) + 'Acceso denegado: esta página es solo para usuarios ' + pg['rol'] + '.' + chr(39) + ');', '  END IF;', 'END;']))}",
                ",p_process_clob_language=>'PLSQL'", ");"]
    for bn, codigo, msg in pg.get("procesos", []):
        pid_ = nid()
        out += ["wwv_flow_imp_page.create_page_process(", f" p_id=>wwv_flow_imp.id({pid_})", f",p_process_sequence=>{seq}",
                ",p_process_point=>'AFTER_SUBMIT'", ",p_process_type=>'NATIVE_PLSQL'", f",p_process_name=>{lit(bn.title() + ' (pagina ' + str(pid) + ')')}",
                f",p_process_sql_clob=>{lit('BEGIN' + chr(10) + '  ' + codigo + chr(10) + 'END;')}", ",p_process_clob_language=>'PLSQL'",
                ",p_error_display_location=>'INLINE_IN_NOTIFICATION'", f",p_process_when_button_id=>wwv_flow_imp.id({botones[bn]})",
                f",p_process_success_message=>{lit(msg)}", ");"]
        seq += 10
    out += ["end;", "/"]
    return "\n".join(out)


def items_menu():
    out = []
    for i, pg in enumerate(PAGINAS):
        out += ["wwv_flow_imp_shared.create_list_item(", f" p_id=>wwv_flow_imp.id({nid()})", f",p_list_item_display_sequence=>{3000 + i * 10}",
                f",p_list_item_link_text=>{lit(pg['nombre'])}", f",p_list_item_link_target=>'f?p=&APP_ID.:{pg['id']}:&APP_SESSION.::&DEBUG.:::'",
                f",p_list_item_icon=>'{pg['icono']}'"]
        if pg["rol"]:
            out += [",p_list_item_disp_cond_type=>'EXPRESSION'", f",p_list_item_disp_condition=>'fn_tiene_rol(:APP_USER,''{pg['rol']}'')'",
                    ",p_list_item_disp_condition2=>'PLSQL'"]
        out += [",p_list_item_current_type=>'COLON_DELIMITED_PAGE_LIST'", f",p_list_item_current_for_pages=>'{pg['id']}'", ");"]
    return "\n".join(out)


def main():
    src = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path.home() / "Downloads/appWheels.sql").read_text(encoding="utf-8")
    # 1) items del menu: al final del bloque de la lista "Navigation Menu"
    i = src.index(",p_name=>'Navigation Menu'")
    fin = src.index("\nend;\n/", i)
    src = src[:fin] + "\n" + items_menu() + src[fin:]
    # 2) paginas nuevas antes de la definicion de despliegue
    marca = "prompt --application/deployment/definition"
    paginas = "\n".join(pagina(p) for p in PAGINAS)
    src = src.replace(marca, paginas + "\n" + marca, 1)
    out = BASE / "appWheels_entrega3.sql"
    out.write_text(src, encoding="utf-8")
    print("->", out, f"{len(src):,} bytes, {len(PAGINAS)} paginas nuevas")


if __name__ == "__main__":
    main()
