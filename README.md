# UCTP-SA

Prototipo ejecutable para generación sintética, verificación, línea base, SA y reportes UCTP.

## Alcance real

Incluye generador, instancia testigo, línea base voraz, Simulated Annealing, verificador independiente, reportes por estudiante, comparación y contratos Pydantic v1.0. No incluye las 12 instancias completas ni las 120 corridas académicas; backend Express y frontend Angular están fuera de alcance.

## Instalación

Python 3.10 o superior.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

## Flujo completo

```bash
uctp-sa generate --profile low --seed 1001 --output output/low-1001
uctp-sa baseline --instance output/low-1001/instance.json --output output/low-1001/baseline.json --seed 101
uctp-sa verify --instance output/low-1001/instance.json --solution output/low-1001/baseline.json --output output/low-1001/report.json
uctp-sa sa --instance output/low-1001/instance.json --initial output/low-1001/baseline.json --output output/low-1001/solution.json --seed 101 --iterations 36000 --seconds 180
uctp-sa verify --instance output/low-1001/instance.json --solution output/low-1001/solution.json --output output/low-1001/optimized_report.json
uctp-sa compare --instance output/low-1001/instance.json --baseline output/low-1001/report.json --optimized output/low-1001/optimized_report.json --baseline-solution output/low-1001/baseline.json --optimized-solution output/low-1001/solution.json --output output/low-1001/comparison.json
uctp-sa schema export --out schemas/
```

## Comandos

| Comando | Ejemplo |
|---|---|
| `generate` | `uctp-sa generate --profile custom --sections 6 --students 20 --teachers 3 --rooms 4 --seed 4242 --output output/demo` |
| `baseline` | `uctp-sa baseline --instance output/demo/instance.json --output output/demo/baseline.json --seed 4242` |
| `verify` | `uctp-sa verify --instance ... --solution ... --output output/demo/report.json` |
| `sa` | `uctp-sa sa --instance ... --initial ... --output ... --seed 101 --iterations 500 --seconds 10` |
| `compare` | `uctp-sa compare --instance ... --baseline ... --optimized ... --output output/demo/comparison.json` |
| `experiment` | `uctp-sa experiment --profile low --seeds 10 --iterations 36000` |
| `schema export` | `uctp-sa schema export --out schemas/` |

El SA admite `--w PESO_U`, `--p PESO_E`, `--audit-every N`, `--progress-file PATH`, `--progress-every N`, `--cancel-file PATH` y `--json-errors`. En Windows, el archivo de cancelación es el mecanismo confiable.

## Contratos y versionado

Todos los documentos usan `schema_version: "1.0"`, `generated_by` y `created_at` UTC. Se aceptan documentos v0.1 al leer y se migra explícitamente a v1.0; al escribir siempre se usa v1.0. Una solución contiene `instance_id` e `instance_sha256`; el hash usa JSON canónico con claves ordenadas y separadores `,` y `:`.

Los JSON Schema se generan con `schema export`. Después de cambiar un modelo, exportar nuevamente y confirmar con pytest que `schemas/` coincide.

## Códigos de salida

| Código | Significado |
|---:|---|
| 0 | Éxito |
| 1 | Error inesperado |
| 2 | Entrada inválida |
| 3 | Solución inicial infactible |
| 4 | Tope de tiempo; solución válida guardada |
| 5 | Cancelada; mejor solución guardada |

Errores JSON opcionales: `uctp-sa --json-errors ...` escribe `{"code": ..., "error_type": ..., "message": ..., "path": ...}` en stderr.

## Estructura

```text
src/uctp_sa/contracts/   modelos Pydantic y migración
src/uctp_sa/generator.py generador sintético
src/uctp_sa/baseline.py  línea base voraz
src/uctp_sa/sa.py        motor SA
src/uctp_sa/verifier.py  verificación independiente
src/uctp_sa/comparison.py comparación antes/después
schemas/                 JSON Schemas v1.0
output/                  resultados ignorados por git
docs/                    arquitectura
```

## Límites conocidos

El SA tiene topes por iteraciones y segundos. Los movimientos duros se validan tras la propuesta y se deshacen si quedan inválidos. La ejecución de una solución se puede cancelar mediante archivo o señal POSIX; en Windows se recomienda el archivo.
