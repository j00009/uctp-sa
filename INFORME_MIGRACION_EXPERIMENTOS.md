# Informe de migración de experimentos

Fecha: 2026-12-16

## Migraciones aplicadas

| Nombre anterior | Nombre nuevo | Estado |
|---|---|---|
| `output/experiments/20261215-213101` | `output/experiments/low-500-a-d-20261215-213101` | Migrado |
| `output/experiments/20261215-213233` | `output/experiments/low-500-a-d-20261215-213233` | Migrado |
| `output/experiments/20261216-010212` | `output/experiments/low-36k-a-d-20261216-010212` | Migrado |
| `output/experiments/20261216-135440` | `output/experiments/medium-500-a-20261216-135440` | Migrado |
| `output/experiments/20261216-135659` | `output/experiments/medium-36k-a-d-20261216-135659` | Migrado |

## Archivos preservados

- Los resultados JSON y resúmenes originales no fueron modificados.
- Se verificó la conservación de todos los archivos originales antes y después de cada renombrado.
- Se añadió únicamente `experiment_metadata.json` dentro de las cinco nuevas raíces como metadato lateral de trazabilidad.
- El registro reversible está en `MIGRACION_RENOMBRADO_EXPERIMENTOS.json`.

## Conservación explícita

- `output/experiments/20261215-213302` permaneció intacto.
- `output/experiments/20261215-214330` permaneció intacto.
- `output/experiments/low/` permaneció intacto.
- `output/experiments/medium/` permaneció intacto.

## Verificaciones realizadas

- Suite Python: `73 passed`, `1` warning de SciPy por empate Wilcoxon en una prueba existente.
- Backend: `npx tsc --noEmit` completado sin errores.
- Frontend: `npx ng build` completado sin errores.
- API: `GET /api/v1/experiments` descubrió los cinco experimentos migrados y el layout histórico agregado `low`.
- Los experimentos parciales no poseen `experiment_summary.json` y, por ello, no eran ni son descubribles como experimentos completos.

## Compatibilidad

- Se mantienen los directorios históricos basados en timestamps.
- Se mantienen los layouts agregados `low/` y `medium/`.
- `experiments.ts` continúa descubriendo resúmenes dentro de directorios antiguos y nuevos.
- Los esquemas de resultados existentes no fueron modificados.
