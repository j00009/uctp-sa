# UCTP-SA

Prototipo web para el University Course Timetabling Problem (UCTP): genera instancias sintéticas, construye horarios, los optimiza con Simulated Annealing (SA), los verifica y compara los resultados.

## Qué hace

Tiene un núcleo de cálculo en Python, una API en Express y una interfaz en Angular. La API ejecuta las operaciones a través de la CLI de Python y guarda instancias, trabajos y resultados como archivos JSON locales.

Desde la interfaz se puede:

- Crear y consultar instancias, con perfiles predefinidos o configuración propia.
- Generar una solución de línea base y ejecutar SA con parámetros configurables.
- Ver el progreso y el historial de trabajos, cancelar una ejecución de SA y descargar los JSON.
- Verificar soluciones, compararlas con la línea base y revisar resultados por estudiante.
- Consultar experimentos ya generados en `output/experiments`.

Es un prototipo local: no tiene autenticación, base de datos ni cola de trabajos. Los experimentos no se lanzan desde la web.

## Requisitos

- Python 3.10 o superior
- Node.js y npm

## Instalación

Desde la raíz del repositorio, crea el entorno virtual e instala el núcleo.

Windows (PowerShell):

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

Linux/macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Si PowerShell bloquea la activación, ejecuta antes `Set-ExecutionPolicy -Scope Process RemoteSigned`. Si bloquea `npm`, usa `npm.cmd`.

Luego instala las dependencias web:

```bash
cd backend
npm install
cd ../frontend
npm install
cd ..
```

## Ejecutar

En dos terminales, desde la raíz:

```bash
# Terminal 1: API en http://localhost:3000
cd backend
npm run dev
```

```bash
# Terminal 2: web en http://localhost:4200
cd frontend
npm start
```

Abre `http://localhost:4200`. La interfaz usa `http://localhost:3000/api/v1` por defecto y la URL se puede cambiar desde la aplicación.

El backend detecta el entorno `.venv`. Para usar otro intérprete, define `UCTP_PYTHON` antes de iniciarlo:

- PowerShell: `$env:UCTP_PYTHON = "C:\ruta\al\python.exe"`
- Linux/macOS: `export UCTP_PYTHON=/ruta/al/python`

## Pruebas y compilación

Con el entorno virtual activado, desde la raíz:

```bash
pytest
```

```bash
cd backend
npm run build
cd ../frontend
npm run build
cd ..
```

## CLI

El núcleo también funciona sin la interfaz web. Flujo completo:

```bash
uctp-sa generate --profile low --seed 1001 --output output/low-1001
uctp-sa baseline --instance output/low-1001/instance.json --output output/low-1001/baseline.json --seed 101
uctp-sa verify --instance output/low-1001/instance.json --solution output/low-1001/baseline.json --output output/low-1001/report.json
uctp-sa sa --instance output/low-1001/instance.json --initial output/low-1001/baseline.json --output output/low-1001/solution.json --seed 101 --iterations 36000 --seconds 180
uctp-sa verify --instance output/low-1001/instance.json --solution output/low-1001/solution.json --output output/low-1001/optimized_report.json
uctp-sa compare --instance output/low-1001/instance.json --baseline output/low-1001/report.json --optimized output/low-1001/optimized_report.json --baseline-solution output/low-1001/baseline.json --optimized-solution output/low-1001/solution.json --output output/low-1001/comparison.json
```

Otros comandos:

```bash
uctp-sa generate --profile custom --sections 6 --students 20 --teachers 3 --rooms 4 --seed 4242 --output output/demo
uctp-sa experiment --profile low --seeds 10 --iterations 36000
uctp-sa schema export --out schemas/
```

`sa` admite además `--w PESO_U`, `--p PESO_E`, `--audit-every N`, `--progress-file PATH`, `--progress-every N`, `--cancel-file PATH` y `--json-errors`.

## Formato de salida

Los JSON incluyen `schema_version: "1.0"`, `generated_by` y `created_at` en UTC. Los documentos v0.1 se migran a v1.0 al leerlos, y siempre se escribe en v1.0. Cada solución guarda `instance_id` e `instance_sha256`, calculado sobre JSON canónico (claves ordenadas, separadores `,` y `:`).

| Código de salida | Significado |
|---|---|
| 0 | Éxito |
| 1 | Error inesperado |
| 2 | Entrada inválida |
| 3 | Solución inicial infactible |
| 4 | Límite de tiempo, con solución válida guardada |
| 5 | Cancelado, con la mejor solución guardada |

Con `--json-errors`, los errores se escriben en stderr como JSON.

## Estructura

| Carpeta | Contenido |
|---|---|
| `src/uctp_sa/` | Generador, línea base voraz, SA, verificador, comparación y contratos |
| `backend/` | API Express que coordina las ejecuciones de Python |
| `frontend/` | Aplicación Angular |
| `schemas/` | JSON Schema v1.0 |
| `backend/data/`, `output/` | Datos y resultados locales (fuera de Git) |

## Límites del optimizador

SA se detiene al llegar al máximo de iteraciones o de segundos. Cada movimiento se valida y se deshace si deja la solución inválida. Una ejecución se puede cancelar con un archivo o una señal POSIX; en Windows usa el archivo.
