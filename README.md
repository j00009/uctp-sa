# UCTP-SA

Prototipo web para generar instancias sintéticas del University Course Timetabling Problem (UCTP), construir y optimizar horarios con Simulated Annealing (SA), verificarlos y comparar resultados.

## Estado y alcance

El proyecto incluye un núcleo de cálculo en Python, una API REST en Express y una interfaz web en Angular. El backend web delega las operaciones UCTP a la CLI Python; conserva instancias, trabajos y artefactos como archivos JSON locales.

Desde la interfaz se puede:

- Crear y consultar instancias con perfiles disponibles o configuración personalizada.
- Generar una solución de línea base y ejecutar SA con parámetros configurables.
- Consultar progreso e historial de trabajos, cancelar una ejecución de SA y descargar artefactos JSON.
- Verificar soluciones, comparar línea base y solución optimizada, y revisar resultados por estudiante.
- Consultar resultados de experimentos previamente generados, cuando están disponibles en `output/experiments`.

Es un prototipo local, no un servicio multiusuario desplegado: no incorpora autenticación ni una base de datos o cola de trabajos dedicada. La vista de experimentos consulta resultados existentes; no inicia nuevas campañas desde la web. Las instancias y corridas académicas completas deben generarse aparte si se requieren.

## Requisitos

- Python 3.10 o superior.
- Node.js y npm para el backend y frontend.

## Instalación

Desde la raíz del repositorio, instala el núcleo Python. El entorno `.venv` también es detectado automáticamente por el backend:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Instala las dependencias de cada aplicación web:

```bash
cd backend && npm install
cd ../frontend && npm install
```

## Ejecutar la aplicación web

Inicia cada proceso en una terminal distinta, desde la raíz del repositorio:

```bash
# Terminal 1: API Express, http://localhost:3000
cd backend && npm run dev
```

```bash
# Terminal 2: aplicación Angular, http://localhost:4200
cd frontend && npm run start
```

Abre `http://localhost:4200`. La interfaz usa por defecto la API en `http://localhost:3000/api/v1`; la URL se puede cambiar desde la aplicación. Para seleccionar explícitamente el intérprete Python del backend, configura `UCTP_PYTHON` antes de iniciarlo. En Linux/macOS, por ejemplo, puede apuntar a `.venv/bin/python`.

## Instalación de desarrollo y pruebas

Con el entorno Python activado, ejecuta las pruebas del núcleo desde la raíz:

```bash
pytest
```

Para compilar los proyectos web:

```bash
cd backend && npm run build
cd ../frontend && npm run build
```

## CLI Python

También se puede usar el núcleo directamente sin la interfaz web. Ejemplo de flujo completo:

```bash
uctp-sa generate --profile low --seed 1001 --output output/low-1001
uctp-sa baseline --instance output/low-1001/instance.json --output output/low-1001/baseline.json --seed 101
uctp-sa verify --instance output/low-1001/instance.json --solution output/low-1001/baseline.json --output output/low-1001/report.json
uctp-sa sa --instance output/low-1001/instance.json --initial output/low-1001/baseline.json --output output/low-1001/solution.json --seed 101 --iterations 36000 --seconds 180
uctp-sa verify --instance output/low-1001/instance.json --solution output/low-1001/solution.json --output output/low-1001/optimized_report.json
uctp-sa compare --instance output/low-1001/instance.json --baseline output/low-1001/report.json --optimized output/low-1001/optimized_report.json --baseline-solution output/low-1001/baseline.json --optimized-solution output/low-1001/solution.json --output output/low-1001/comparison.json
uctp-sa schema export --out schemas/
```

| Comando | Ejemplo |
|---|---|
| `generate` | `uctp-sa generate --profile custom --sections 6 --students 20 --teachers 3 --rooms 4 --seed 4242 --output output/demo` |
| `baseline` | `uctp-sa baseline --instance output/demo/instance.json --output output/demo/baseline.json --seed 4242` |
| `verify` | `uctp-sa verify --instance ... --solution ... --output output/demo/report.json` |
| `sa` | `uctp-sa sa --instance ... --initial ... --output ... --seed 101 --iterations 500 --seconds 10` |
| `compare` | `uctp-sa compare --instance ... --baseline ... --optimized ... --output output/demo/comparison.json` |
| `experiment` | `uctp-sa experiment --profile low --seeds 10 --iterations 36000` |
| `schema export` | `uctp-sa schema export --out schemas/` |

SA admite `--w PESO_U`, `--p PESO_E`, `--audit-every N`, `--progress-file PATH`, `--progress-every N`, `--cancel-file PATH` y `--json-errors`. En Windows, el archivo de cancelación es el mecanismo confiable.

## Contratos y salida

Los documentos JSON generados usan `schema_version: "1.0"`, `generated_by` y `created_at` UTC. Se aceptan documentos v0.1 al leer y se migran explícitamente a v1.0; al escribir siempre se usa v1.0. Una solución contiene `instance_id` e `instance_sha256`; el hash usa JSON canónico con claves ordenadas y separadores `,` y `:`. Los JSON Schema se generan con `uctp-sa schema export --out schemas/`.

Los códigos de salida de la CLI son: 0 éxito, 1 error inesperado, 2 entrada inválida, 3 solución inicial infactible, 4 límite de tiempo con solución válida guardada y 5 ejecución cancelada con la mejor solución guardada. Los errores JSON opcionales se escriben en stderr.

## Componentes principales

- `src/uctp_sa/`: generador, línea base voraz, motor SA, verificador, comparación y contratos.
- `backend/`: API Express y coordinación de ejecuciones Python.
- `frontend/`: aplicación Angular.
- `schemas/`: JSON Schema v1.0.
- `backend/data/` y `output/`: datos y resultados locales; se excluyen de Git.

## Límites del optimizador

SA tiene topes por iteraciones y segundos. Los movimientos duros se validan tras cada propuesta y se deshacen si dejan la solución inválida. Una ejecución se puede cancelar mediante archivo o señal POSIX; en Windows se recomienda el archivo.
