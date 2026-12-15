# Plan de levantamiento web — UCTP-SA

## 1. Objetivo

Levantar una aplicación web para operar el prototipo UCTP-SA sin modificar su núcleo de optimización.

La interfaz debe permitir:

- generar instancias sintéticas;
- construir líneas base;
- ejecutar SA;
- consultar progreso y cancelación;
- verificar soluciones;
- comparar línea base y SA;
- mostrar resultados por estudiante y día;
- descargar reportes JSON;
- conservar trazabilidad y ejecutar experimentos multisemilla.

## 2. Arquitectura propuesta

```text
Angular
  -> HTTP/REST
Express
  -> servicio de procesos Python
  -> ejecución de módulos o CLI UCTP-SA
  -> almacenamiento de trabajos y archivos
Python UCTP-SA
  -> generación
  -> línea base
  -> SA
  -> verificación
  -> comparación
```

## 3. Partes responsables

### Núcleo Python

Responsable de:

- generación sintética;
- solución testigo;
- línea base voraz;
- SA;
- verificación independiente;
- reportes por estudiante;
- contratos Pydantic;
- JSON Schemas;
- trazabilidad;
- experimentos.

No debe contener HTML ni reglas específicas de Angular.

### Backend Express

Responsable de:

- autenticación futura, si se requiere;
- validación de peticiones HTTP;
- creación de trabajos;
- ejecución del proceso Python;
- lectura de progreso;
- cancelación;
- almacenamiento temporal o permanente;
- entrega de archivos;
- cola de trabajos.

### Frontend Angular

Responsable de:

- formularios;
- navegación;
- estado de cada trabajo;
- tablas y gráficos;
- calendario por estudiante;
- descarga de archivos;
- presentación de errores;
- visualización de progreso.

Angular no debe recalcular ventanas, conflictos, `U`, `E` ni porcentajes.

## 4. Tecnologías sugeridas

- Frontend: Angular 17 o superior.
- Backend: Express con TypeScript.
- Datos: JSON y SQLite inicialmente.
- Integración inicial: llamadas a la CLI mediante `child_process`.
- Base de datos futura: PostgreSQL si se habilitan usuarios y persistencia durable.
- Comunicación: REST JSON; WebSocket opcional para progreso en tiempo real.

## 5. Primera versión

### Funciones obligatorias

1. Generar una instancia.
2. Construir línea base.
3. Ejecutar SA.
4. Consultar progreso.
5. Cancelar una ejecución.
6. Verificar línea base y SA.
7. Comparar antes y después.
8. Descargar JSON.

### Fuera de la primera versión

- usuarios reales y permisos;
- pilotos institucionales;
- modificación manual del horario;
- backend distribuido;
- carga masiva masiva;
- integración con datos reales;
- edición visual avanzada;
- exportación PDF formal.

## 6. API REST mínima

### Generación

```http
POST /api/v1/instances
```

Cuerpo:

```json
{
  "profile": "low",
  "seed": 2027,
  "grid": "config/grids/uctm-reference.json"
}
```

### Crear línea base

```http
POST /api/v1/jobs/baseline
```

Cuerpo:

```json
{
  "instance_id": "uuid",
  "seed": 2027
}
```

### Ejecutar SA

```http
POST /api/v1/jobs/sa
```

Cuerpo:

```json
{
  "instance_id": "uuid",
  "initial_solution_id": "uuid",
  "seed": 101,
  "iterations": 36000,
  "maximum_seconds": 180,
  "w": 2,
  "p": 3,
  "tope_diario": 4,
  "audit_every": 500
}
```

### Consultar trabajo

```http
GET /api/v1/jobs/:jobId
```

Estados sugeridos:

- `queued`;
- `running`;
- `finished`;
- `cancelled`;
- `failed`;
- `time_limit`.

### Cancelar trabajo

```http
DELETE /api/v1/jobs/:jobId
```

### Verificación

```http
POST /api/v1/jobs/:jobId/verify
```

### Comparación

```http
POST /api/v1/compare
```

Cuerpo:

```json
{
  "instance_id": "uuid",
  "baseline_job_id": "uuid",
  "optimized_job_id": "uuid"
}
```

### Descargar artefactos

```http
GET /api/v1/jobs/:jobId/artifacts
GET /api/v1/jobs/:jobId/artifacts/:name
```

## 7. Modelo inicial de persistencia

Se puede comenzar con SQLite y, después, migrar a PostgreSQL.

### Tablas mínimas

- `jobs`;
- `instances`;
- `solutions`;
- `verifier_reports`;
- `student_reports`;
- `comparisons`;
- `logs`.

Campos mínimos de `jobs`:

- identificador;
- tipo;
- estado;
- perfil;
- semilla;
- parámetros JSON;
- ruta de salida;
- inicio;
- actualización;
- fin;
- código de salida;
- mensaje de error.

## 8. Contratos del backend

El backend debe validar antes de llamar a Python:

- perfil permitido;
- semillas enteras;
- iteraciones mayores que cero;
- segundos mayores que cero;
- `w` y `p` no negativos;
- `tope_diario` mayor o igual a uno;
- identidad de instancia-solución;
- existencia de archivos requeridos.

Debe reutilizar los códigos de salida existentes:

| Código | Significado |
|---:|---|
| 0 | éxito |
| 1 | error inesperado |
| 2 | identidad o entrada inválida |
| 3 | solución inicial infactible |
| 4 | límite de tiempo alcanzado |
| 5 | cancelada |

## 9. Seguridad y aislamiento

- ejecutar Python fuera del proceso principal de Express;
- limitar duración y concurrencia;
- asignar directorio de trabajo exclusivo por job;
- no permitir rutas arbitrarias recibidas por HTTP;
- validar rutas antes de leer o descargar;
- registrar `git_commit`, `git_dirty`, Python y parámetros efectivos;
- usar nombres aleatorios para artefactos;
- eliminar temporales según política definida;
- reservar recursos antes de habilitar múltiples ejecuciones simultáneas.

## 10. Flujo Angular

### Pantallas mínimas

1. Crear instancia.
2. Detalle de instancia.
3. Ejecutar línea base.
4. Ejecutar SA.
5. Estado y progreso del trabajo.
6. Resultado agregado.
7. Comparación antes/después.
8. Calendario por estudiante.
9. Descarga de JSON.
10. Historial de ejecuciones.

### Componentes sugeridos

- formulario de instancia;
- selector de perfil;
- selector de semillas;
- formulario de parámetros SA;
- tabla de progreso;
- tarjetas de `V`, `U`, `E` y conflictos;
- tabla de comparación;
- buscador de estudiante;
- tabla o cuadrícula de lunes a viernes;
- lista de bloques ocupados por clase;
- descarga de artefactos;
- vista de errores.

## 11. Visualización por estudiante

Para cada estudiante mostrar:

- ventanas totales;
- días con una clase;
- exceso sobre el tope;
- máximo de clases por día;
- cada día con:
  - bloques ocupados;
  - sección;
  - sala;
  - número de clases;
  - ventanas del día.

Representación sugerida:

```text
Estudiante | Lunes | Martes | Miércoles | Jueves | Viernes | Ventanas
EST0001    | B1     | B3     | B5/B6     | B1/B5   | B3/B6   | 5
```

Bajo esta tabla se puede mostrar el detalle de cada bloque con sección y sala.

## 12. Plan por etapas

### Etapa 0 — Preparación

Duración estimada: medio día.

- crear estructura Express;
- crear estructura Angular;
- documentar variables de entorno;
- acordar rutas de archivos;
- verificar que `.venv` existe en el servidor;
- comprobar que la CLI está accesible.

Entregables:

- repositorio web;
- scripts de desarrollo;
- archivo de configuración.

### Etapa 1 — Backend mínimo

Duración estimada: 2 días.

- endpoint de salud;
- endpoint de generación;
- endpoint de línea base;
- validación básica;
- almacenamiento temporal;
- ejecución `child_process`.

Entregable:

- backend capaz de generar instancias y ejecutar línea base mediante API.

### Etapa 2 — Jobs y SA

Duración estimada: 3 días.

- cola de trabajos;
- ejecución SA;
- consulta de estado;
- cancelación;
- progreso JSON;
- bitácora;
- persistencia SQLite.

Entregable:

- ejecución larga controlada desde la API.

### Etapa 3 — Reportes y comparación

Duración estimada: 2 días.

- endpoint de verificación;
- endpoint de comparación;
- generación de reportes por estudiante;
- descarga de artefactos;
- validación de identidad instancia-solución.

Entregable:

- API completa para el flujo antes/después.

### Etapa 4 — Angular base

Duración estimada: 3 días.

- rutas principales;
- servicios HTTP;
- formularios;
- historial de trabajos;
- vista de progreso;
- manejo de errores.

Entregable:

- navegación funcional sin visualizaciones avanzadas.

### Etapa 5 — Visualización UCTP

Duración estimada: 3 días.

- tarjetas de métricas;
- gráfico de comparación;
- tabla por estudiantes;
- cuadrícula semanal;
- detalle de bloques, sección y sala;
- descarga de JSON.

Entregable:

- prototipo web usable por el equipo académico.

### Etapa 6 — Integración y prueba

Duración estimada: 2 días.

- prueba extremo a extremo;
- un perfil bajo;
- una semilla;
- generación, línea base, SA, verificación y comparación;
- ejecución cancelada;
- ejecución de límite de tiempo;
- revisión de permisos de archivos.

Entregable:

- demostración completa y estable.

## 13. Criterios de aceptación

El levantamiento se considera terminado cuando:

- Angular puede crear una instancia;
- Express ejecuta el núcleo sin conocer reglas UCTP internas;
- un usuario puede ejecutar SA;
- el progreso se actualiza en intervalos definidos;
- una cancelación mantiene la mejor solución válida;
- ambos reportes tienen cero conflictos duros;
- `comparison.json` muestra `V`, `U`, `E`, máximo y reducción;
- el detalle por estudiante muestra día, bloques, sección y sala;
- los artefactos se descargan desde Express;
- los códigos de salida se presentan correctamente;
- los parámetros reales y la identidad quedan registrados;
- las pruebas completas siguen pasando.

## 14. Comandos de referencia

```bash
uctp-sa generate --profile low --seed 2027 --output output/manual
uctp-sa baseline --instance output/manual/instance.json --output output/manual/baseline_solution.json --seed 2027
uctp-sa verify --instance output/manual/instance.json --solution output/manual/baseline_solution.json --output output/manual/baseline_report.json
uctp-sa sa --instance output/manual/instance.json --initial output/manual/baseline_solution.json --output output/manual/sa_solution.json --seed 101 --seconds 180 --iterations 36000 --w 2 --p 3 --audit-every 500
uctp-sa verify --instance output/manual/instance.json --solution output/manual/sa_solution.json --output output/manual/sa_report.json
uctp-sa compare --instance output/manual/instance.json --baseline output/manual/baseline_report.json --optimized output/manual/sa_report.json --baseline-solution output/manual/baseline_solution.json --optimized-solution output/manual/sa_solution.json --baseline-students output/manual/baseline_report_students.json --optimized-students output/manual/sa_report_students.json --output output/manual/comparison.json --w 2 --p 3 --tope-diario 4
```

## 15. Recomendación de entrega

Solicitar al compañero que entregue:

- proyecto Angular;
- proyecto Express;
- archivo README de instalación;
- variables de entorno;
- scripts de ejecución;
- colección o OpenAPI de endpoints;
- instrucciones Docker, si aplica;
- pruebas básicas backend/frontend;
- ejemplo de ejecución completo;
- capturas de las pantallas principales.
