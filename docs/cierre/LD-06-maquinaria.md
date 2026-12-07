# LD-06 · Circuito de maquinaria y RN-07

## Requisito y punto de partida

RN-07 pide registrar cada máquina o ejemplar al ingresar y generar la lista de repuestos que se debe mantener en stock. La lista del circuito se forma a partir de compatibilidades indicadas por el Encargado durante el alta o al incorporar repuestos a una máquina existente. La ficha consulta los datos vigentes del inventario, incluida su ubicación. [Dominio canónico](../dominio/dominio.md#4-reglas-de-negocio)

Rama `cierre/maquinaria-reconocimiento`, base `2a0d25f8b4cdedafdd236a17aa02a23724255b10`. Se revisaron la consigna adjunta, la documentación funcional y el historial integrado. El informe oficial del 27/11/2026 como documento independiente no estaba disponible en el repositorio ni entre los adjuntos examinados.

El PR #68 había incorporado el formulario, la relación `maquinas_repuestos` y las reglas de compatibilidad en incidencias, consumos y reservas. En el commit base, el formulario enviaba un POST sin ruta de alta y recibía `405 Method Not Allowed`. El QR apuntaba a `/maquinas/<código>`, una ficha que React todavía no tenía. Los tests previos preparaban repuestos sin las asociaciones requeridas desde ese PR. Los PR #67, #69 y #70 se revisaron por su relación con Compras, permisos e inicialización.

## Circuito implementado

- **Alta transaccional.** El Encargado indica código, nombre, tipo y TAG del ejemplar. Puede completar línea, área y estado. Se guardan juntos la máquina, los repuestos nuevos que haya indicado y los vínculos pertinentes. Un código duplicado devuelve `409`, incluso si se envía en simultáneo. Los repuestos nuevos se crean con stock cero.
- **Compatibilidad explícita.** Se reutiliza la tabla muchos a muchos del PR #68. Un mismo registro de repuesto se comparte entre máquinas y el stock se mantiene en `repuestos`. El Encargado también puede agregar vínculos a un ejemplar anterior. Es posible registrar una máquina con una lista vacía y completarla al confirmar la compatibilidad. La migración no infiere vínculos a partir de consumos.
- **Catálogo y ficha.** Encargado y Mantenimiento tienen acceso al catálogo desde el menú principal. Se puede buscar por código o nombre, abrir la ficha, consultar los repuestos con stock físico, reservado y disponible y ver o descargar el QR. El Operario puede abrir la ficha desde el QR y tener la máquina precargada al reportar una incidencia.
- **Permisos.** La documentación funcional no define un rol específico para el alta de maquinaria. Se asignó al Encargado, de acuerdo con la pantalla existente y la administración del inventario. El catálogo API conserva la lectura autenticada que usan los circuitos existentes. Las escrituras exigen JWT válido y rol Encargado. El formulario de ingreso conserva hCaptcha.

### Swagger y pantallas

| Método y ruta de la API | Función |
| --- | --- |
| `GET /api/maquinas` | Lista las máquinas |
| `POST /api/maquinas` | Registra una máquina y sus vínculos, con resultado `201` |
| `GET /api/maquinas/{codigo}` | Devuelve los atributos de la máquina |
| `GET /api/maquinas/{codigo}/repuestos` | Lista compatibilidades con stock disponible y ubicación |
| `PUT /api/maquinas/{codigo}/repuestos` | Agrega vínculos, con resultado `204` |
| `GET /api/maquinas/{codigo}/qr?base_url=…` | Devuelve el PNG del QR |

FastAPI publica el contrato en `/docs` y `/openapi.json`. El frontend usa `/maquinaria` para el catálogo, `/gestionar-maquinas` para el alta y las asociaciones, y `/maquinas/:codigo` para la ficha de destino del QR.

### Migración

`c14f3ac6b711` agrega `maquinas.tipo` como columna anulable y es el único head de Alembic. Para un alta nueva, el tipo es obligatorio y el TAG identifica al ejemplar físico. Las máquinas históricas conservan sus atributos y vínculos, con `tipo = NULL` cuando aún no está definido.

## Evidencia de ejecución · 07/12/2026

| Prueba | Antes | Después |
| --- | --- | --- |
| Alta RN-07 en PostgreSQL | `test_rn07_alta_duplicado_y_consulta` falló con `405` | `201` al registrar y `409` al repetir el código |
| Suite completa | 8 aprobados y 46 fallidos, por falta de compatibilidades en los datos de prueba | **62 aprobados, 0 fallidos**, incluidos 8 casos de integración de maquinaria |
| Migración desde base vacía | Sin esquema | `upgrade head` exitoso en `pharmaplant_ld06_vacia` |
| Migración desde `aa129547a6f0` con datos | `MAQ-LD06-HIST`, TAG `EJ-H1`, vínculo con `REP-LD06-EX`, físico 10, reservado 0, ubicación `EST-LD06` | Se leyeron esos mismos datos después de migrar, con tipo `NULL` |
| Build y lint de frontend | | `pnpm build` y `pnpm lint` exitosos |
| Revisión de Git | | `git diff --check` exitoso |

Las tres bases de verificación pertenecían a un contenedor separado de PostgreSQL **16.15**. Los tests comprobaron asociaciones compartidas, QR en PNG, la incidencia a partir del código del QR, un preventivo con reserva compatible, autenticación `401`, autorización `403` y ausencia de mutaciones ante solicitudes inválidas o denegadas. Starlette informó una deprecación de `TestClient` con `httpx` y Vite informó un bundle minificado mayor a 500 kB.

### Demostración en Chromium y por HTTP

En un Chromium aislado, el formulario de Encargado registró `MAQ-LD06-WEB` con `201` y mostró el comprobante. Repetir el código devolvió `409`. Se encontró la ficha buscando por nombre y por código. La descarga del PNG se decodificó y devolvió `http://localhost:5177/maquinas/MAQ-LD06-WEB`. La ficha también se probó como Mantenimiento a 390 px, sin desborde horizontal ni acceso al botón de administración.

Como Operario, se abrió la URL leída del PNG y se usó **Reportar incidencia**. El formulario precargó `MAQ-LD06-WEB` y registró la incidencia **#1**. El Encargado planificó desde el navegador el preventivo **#1** para la misma máquina. Como Mantenimiento, una petición HTTP creó la reserva **#1** de una unidad del repuesto compatible `REP-LD06-EX`. PostgreSQL confirmó la incidencia `reportada` y la reserva `activa`, con stock **10 físico / 1 reservado / 9 disponible** tras reservar.

También se probó **Escanear QR** con una cámara virtual de Chromium que reprodujo el PNG generado. El lector identificó `MAQ-LD06-WEB`, el formulario devolvió `201` al reportar y PostgreSQL confirmó la incidencia **#2** en estado `reportada`.

Por HTTP directo a Uvicorn, crear sin JWT devolvió `401`. Operario, Mantenimiento y Gerencia recibieron `403`. Encargado creó `MAQ-LD06-HTTP` con `201` y recibió `409` al duplicar el código. Agregar dos veces el mismo repuesto devolvió `204` ambas veces y la lista mostró un solo vínculo. La descarga de QR como Operario devolvió `200 image/png`.

| Máquina persistida | Tipo y TAG | Repuestos consultados en PostgreSQL |
| --- | --- | --- |
| `MAQ-LD06-HIST` | `NULL`, `EJ-H1` | `REP-LD06-EX` |
| `MAQ-LD06-HTTP` | Bomba, `EJ-HTTP` | `REP-LD06-EX` y `REP-LD06-OTRO` |
| `MAQ-LD06-WEB` | Envasadora, `EJ-WEB-01` | `REP-LD06-EX` y `MAQ-LD06-WEB-REP` |

`REP-LD06-EX` fue compartido por los tres ejemplares desde una sola fila de inventario, con **10 físicas, 0 reservadas y 10 disponibles** en `EST-LD06` al consultar la ficha antes de la reserva. La junta nueva `MAQ-LD06-WEB-REP` quedó con **0 físicas, 0 reservadas y 0 disponibles** y sin ubicación.

- [Alta confirmada desde React](capturas/LD-06-alta.png)
- [Ficha de máquina, QR y repuestos compatibles](capturas/LD-06-ficha-qr.png)
- [Ficha móvil como Mantenimiento](capturas/LD-06-ficha-movil.png)
- [Incidencia #1 desde la ficha abierta con el QR](capturas/LD-06-incidencia-qr.png)
- [Incidencia #2 desde el lector con cámara virtual](capturas/LD-06-incidencia-camara.png)

### Prueba manual de RN-07 · 07/12/2026

El equipo registró la envasadora automática `MAQ-RN07-DEMO` con TAG `M-RN07-001`, abrió su ficha y vio el QR. El backend registró `201 Created` para el alta, `200 OK` para la consulta de repuestos y del QR, y `409 Conflict` al intentar registrar otra máquina con el mismo código. La aplicación mostró el mensaje «Ya existe una máquina con ese código».

Una consulta de solo lectura en la base local `pharmaplant` (PostgreSQL 16.15, revisión `c14f3ac6b711`) confirmó una única fila de máquina con el nombre y TAG del alta original, una fila de catálogo por cada código de repuesto y exactamente dos vínculos distintos.

| Repuesto asociado | Físico | Reservado | Disponible | Ubicación |
| --- | ---: | ---: | ---: | --- |
| `REP-USO-DEMO` | 7 | 1 | 6 | `A-01-03` |
| `REP-RN07-DEMO` | 0 | 0 | 0 | Sin asignar |

PostgreSQL aplica claves primarias sobre el código de máquina, el código de repuesto y el par máquina–repuesto.

- [Confirmación del alta de MAQ-RN07-DEMO](capturas/RN07-alta.png)
- [Ficha con QR y stocks de los dos repuestos compatibles](capturas/RN07-ficha-maquina.png)
- [Rechazo del código de máquina duplicado](capturas/RN07-codigo-duplicado.png)

## Archivos involucrados

- **Backend** · [Controlador](../../backend/app/controllers/maquinas.py), [servicio](../../backend/app/services/maquinas.py), [repositorio](../../backend/app/repositories/maquinas.py), [esquemas](../../backend/app/schemas/maquinas.py), [modelo](../../backend/app/models/mantenimiento.py) y [migración](../../backend/alembic/versions/c14f3ac6b711_agregar_tipo_maquina.py).
- **Frontend** · [Catálogo y ficha](../../frontend/src/pages/Maquinaria.tsx), [alta y asociaciones](../../frontend/src/pages/GestionarMaquinas.tsx), [cliente HTTP](../../frontend/src/services/maquinasApi.ts), [rutas](../../frontend/src/App.tsx), [menú](../../frontend/src/pages/MenuPrincipal.tsx), [navegación](../../frontend/src/components/NavegacionPantallas.tsx), [ingreso desde QR](../../frontend/src/pages/Login.tsx), [lector QR](../../frontend/src/components/EscanerQR.tsx) y [reporte de incidencias](../../frontend/src/pages/ReportarIncidencia.tsx).
- **Pruebas** · [Integración de maquinaria](../../backend/tests/test_maquinas.py) y datos de ensayo actualizados en [conftest](../../backend/tests/conftest.py), [concurrencia](../../backend/tests/test_concurrencia.py) y [preventivos](../../backend/tests/test_preventivos.py).

## Reproducción

Para repetir las pruebas en PowerShell, crear un contenedor exclusivo para `pharmaplant_test`, desde la raíz y con el puerto 55436 libre. Los valores de acceso se generan en la sesión.

```powershell
$ld06PgPassword = [guid]::NewGuid().ToString('N')
docker run -d --name pharmaplant-ld06-test -p 127.0.0.1:55436:5432 -e POSTGRES_DB=pharmaplant_test -e POSTGRES_USER=ld06_local -e "POSTGRES_PASSWORD=$ld06PgPassword" postgres:16-alpine
docker exec pharmaplant-ld06-test pg_isready -U ld06_local -d pharmaplant_test
```

Cuando PostgreSQL esté listo, ejecutar desde `backend`.

```powershell
$env:DATABASE_URL = "postgresql+psycopg2://ld06_local:${ld06PgPassword}@127.0.0.1:55436/pharmaplant_test"
$env:JWT_SECRET_KEY = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
uv sync --locked
uv run alembic upgrade head
uv run alembic heads
uv run python -m pytest -p no:cacheprovider -q
uv run python -m pytest -p no:cacheprovider -v tests/test_maquinas.py
```

Para reproducir la actualización con datos, crear otra base descartable, aplicar `alembic upgrade aa129547a6f0`, insertar una máquina, un repuesto y su vínculo y verificar que las tres filas se conserven tras `alembic upgrade head`. La fila de máquina debe seguir teniendo el mismo código y TAG, con el nuevo campo tipo en `NULL`.

Para actualizar el entorno del equipo después de integrar el PR, ejecutar desde la raíz con la base de destino confirmada. El backend del PR #70 aplica Alembic al iniciar.

```powershell
docker compose up -d --build backend frontend
docker compose exec backend uv run --no-sync alembic current
```

### Procedimiento de demostración

1. En un entorno de ensayo, ingresar como Encargado, abrir **Maquinaria** y elegir **Gestionar máquinas**. Registrar código, nombre, tipo y TAG. Asociar un repuesto real de ese catálogo o dar de alta uno de ensayo. Comprobar la confirmación y repetir el código para verificar el rechazo.
2. Buscar la máquina por nombre y por código. Abrir su ficha, revisar el stock y la ubicación y descargar el QR. Registrar un segundo ejemplar con el mismo repuesto existente y comprobar que ambos lo muestran.
3. Como Operario, escanear el QR desde **Reportar incidencia**. Verificar la máquina identificada y enviar un reporte de ensayo. También se puede abrir el vínculo del QR y usar **Reportar incidencia** desde la ficha. Para el escaneo con cámara, usar `localhost` o una dirección HTTPS accesible al dispositivo.
4. Como Encargado, elegir esa máquina al planificar un mantenimiento preventivo. Como Mantenimiento, reservar un repuesto compatible en ese plan. En Swagger, comprobar que un JWT de Mantenimiento recibe `403` al intentar crear otra máquina.

## Fotografía · análisis para el 11/12/2026

| Alternativa | Complejidad y tiempo estimado | Precisión y datos necesarios | Costo, dependencias y defensa |
| --- | --- | --- | --- |
| Decodificar QR o barras en la foto y aplicar OCR local al código impreso cuando corresponda | Baja para una prueba acotada durante los cuatro días, si hay etiquetas legibles | Identificación exacta cuando el código reconocido existe y es único. Necesita fotos de prueba de etiquetas, incluyendo borrosas y desconocidas, sin banco de referencia por pieza | Sin servicios pagos. Se puede reutilizar el lector y ejecutar OCR en local. Demostración repetible sin conexión, con buena luz y fotos guardadas. [Tesseract](https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html) |
| Coincidencia visual local con ORB o AKAZE | Media. Requiere preparar referencias, calibrar aceptación y probar capturas nuevas | Puede funcionar con detalle superficial distintivo. Piezas lisas o casi idénticas, reflejos y cambios de ángulo complican la identificación. Requiere varias fotos catalogadas por repuesto | OpenCV local, sin proveedor. Es reproducible con versiones y referencias fijas, pero arriesgado para la defensa si todavía no hay un conjunto de fotos. [OpenCV](https://docs.opencv.org/4.x/dc/d16/tutorial_akaze_tracking.html) |
| Recuperación visual con embeddings CLIP y referencias del catálogo | Media-alta. Requiere instalar el modelo, indexar fotos y evaluar piezas muy similares. Mejor como siguiente etapa | Devuelve candidatos por parecido. La similitud requiere calibración para distinguir códigos cercanos. Necesita imágenes catalogadas, negativas y capturas independientes | Puede ejecutarse localmente con pesos descargados y sin cobrar por consulta. Depende del tamaño del modelo y la latencia del equipo de defensa. [Artículo CLIP](https://arxiv.org/abs/2103.00020) |

Para la entrega, conviene priorizar **leer un identificador visible en una foto real** mediante QR, barras u OCR y validarlo por coincidencia exacta con el catálogo. Si el código resulta ilegible, desconocido o hay más de un candidato, el flujo debe pedir otra toma o una confirmación explícita. Esta primera etapa identifica piezas etiquetadas. Para piezas sin identificador visible conviene medir ORB o embeddings con referencias reales antes de comprometer precisión o plazos.

Tras resolver el código, consultar PostgreSQL por `repuestos.codigo` y unir `maquinas_repuestos`, `maquinas` y `ubicaciones`. La respuesta debe usar nombre, código, máquinas compatibles, stock vigente y ubicación de esas filas. La demostración debe incluir una pieza conocida, una desconocida y una foto insuficiente. Medir aciertos, rechazos y códigos incorrectos con fotos nuevas, además de repetir la demostración con la conexión externa deshabilitada.

## Coordinación y alcance

La migración parte de `aa129547a6f0`. Si otro PR incorpora una revisión desde esa misma base, coordinar el nuevo encadenamiento para mantener un único head. Los puntos con mayor probabilidad de conflicto son las rutas y el login compartidos con cambios de permisos, `ReportarIncidencia.tsx` con cambios de fotos o evidencias, y las fixtures de LD-02/LD-03 con cambios a la suite. El arranque automático del PR #70 hace que reconstruir el backend aplique las migraciones sobre la URL configurada.

La verificación abarca el circuito de maquinaria de LD-06. El recorrido automatizado usó JWT firmados para usuarios de ensayo en Chromium aislado y el escaneo se comprobó con cámara virtual. La prueba con una cámara física queda pendiente. El reconocimiento por fotografía y los 10 tests unitarios individuales se mantienen fuera de esta entrega. Actualizar el SHA de la evidencia y repetir los checks tras integrar el PR.
