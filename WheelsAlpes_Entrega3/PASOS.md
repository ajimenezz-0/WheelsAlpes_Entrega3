# Wheels Alpes – Entrega 3: puesta en marcha

Arquitectura: **APEX (Oracle 26ai, oracleapex.com)** → `PKG_RESENAS` / `PKG_MONGO` (PL/SQL, `APEX_WEB_SERVICE`)
→ HTTPS → **API puente** (`puente/`, Python/Flask en Render) → **MongoDB Atlas**, BD `proyecto`.

MongoDB ya está creado y poblado (colecciones, validadores, índices y datos).

## 1. Publicar la API puente en Render (gratis)
1. Con **GitHub Desktop** publique esta carpeta (`WheelsAlpes_Entrega3`) como repositorio
   (el `.env` NO se sube: está en `.gitignore`).
2. Entre a <https://render.com> con GitHub → **New → Web Service** → elija el repositorio y configure:
   - *Root Directory*: `puente`
   - *Runtime*: Python 3 · *Instance type*: **Free**
   - *Build Command*: `pip install -r requirements.txt`
   - *Start Command*: `gunicorn api.index:app --bind 0.0.0.0:$PORT --timeout 60`
   - *Environment Variables*: `MONGO_URI` y `API_KEY` (copiar de `.env`), `MONGO_DB` = `proyecto`
   (Alternativa: **New → Blueprint** usa `render.yaml` y solo pide `MONGO_URI` y `API_KEY`.)
3. **Create Web Service**. Pruebe `https://<servicio>.onrender.com/api/ping` → `{"ok": true, "db": "proyecto"}`.
   El plan gratis se duerme tras 15 min sin uso: la primera llamada tarda ~30-50 s.
4. En Atlas → *Network Access* → **Add IP Address** → *Allow access from anywhere* (`0.0.0.0/0`).

## 2. Oracle (APEX → SQL Workshop → SQL Scripts → Upload, y Run en este orden)
| Script | Qué hace |
|---|---|
| `oracle/01_objetos_wheels.sql` | columnas `contrasena` y `duracion_minutos`, tablas `administrador_wheels` y `config_wheels`, `fn_*` y `sp_*` de la app |
| `oracle/00_DATOS_entrega2.sql` | 170 estudiantes, 20 conductores, 150 pasajeros, 20 vehículos (datos de la entrega 2) |
| `oracle/02_viajes_completados.sql` | 602 viajes COMPLETADOS + paradas + solicitudes (mismos IDs que MongoDB) |
| `oracle/03_pkg_mongo_resenas.sql` | `PKG_MONGO` y `PKG_RESENAS` |

Luego, en SQL Commands:
```sql
UPDATE config_wheels SET valor = 'https://<servicio>.onrender.com/api/mongo' WHERE clave = 'API_URL';
UPDATE config_wheels SET valor = '<API_KEY>' WHERE clave = 'API_KEY';
COMMIT;
SELECT pkg_resenas.consulta('RF4_RESUMEN', p_cond => '1000000003') FROM dual;  -- prueba
```

## 3. Importar la app
App Builder → **Import** → `apex/appWheels_entrega3.sql` → *Auto Assign New Application ID*,
parsing schema `WKSP_WORKSPACEFBDAJ` → Install.

## Usuarios de prueba
- Contraseña de todos los estudiantes cargados: la que trae por defecto la columna `contrasena` (`wheels123`).
- Conductor: `m.rodriguez@uniandes.edu.co` (1000000003) – Pasajero: `p1@unal.edu.co` (2000000001).
- Admin (RFC): `admin@wheelsalpes.co` (contraseña en `administrador_wheels`).

## Páginas nuevas (Entrega 3)
| Pág. | Requerimiento | Rol |
|---|---|---|
| 40 | RF1 Crear reseña | Pasajero |
| 41 | RF2 Editar, RF3 Eliminar, RF5 Historial | Pasajero |
| 42 | RF4 Reseñas de un conductor (pública, paginada) | Cualquiera |
| 43 | RF6 Calificar pasajero | Conductor |
| 44 | RF7 Responder, RF8 Eliminar, RF9 Historial (+ destacar) | Conductor |
| 45–47 | RFC1, RFC2, RFC3 | Admin |
| 48 | RFA1 Tablero conductor | Conductor |
| 49 | RFA2 Tablero pasajero | Pasajero |

## Regenerar artefactos
```
cd mongo
python crear_colecciones.py      # colecciones + validadores + índices
python poblar.py <DATOS.sql>     # datos Mongo + oracle/02_viajes_completados.sql
python consultas.py              # ejecuta RFC/RFA, guarda resultados/ y consultas/*.js
python pruebas_invalidas.py      # escenario de prueba 1
python gen_plsql.py              # oracle/03_pkg_mongo_resenas.sql
cd ../apex && python gen_apex.py <appWheels.sql>
```
