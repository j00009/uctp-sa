# Fase 4 — Calibración T0 por tasa de aceptación

## Implementación

Se añadió `calibrate_initial_temperature_acceptance`:

- Usa `Random(seed ^ 0x5F3759)`, independiente del RNG principal.
- Muestrea propuestas factibles sin modificar la secuencia principal.
- Usa bisección sobre T0 para aproximar el promedio de `exp(-ΔC/T0)`.
- El objetivo está limitado entre 0.20 y 0.30.
- Se expone `--acceptance-target` en el comando `uctp-sa sa`.

## Evidencia del test

La prueba pequeña confirmó una tasa medida dentro de ±0.05 del objetivo 0.25.

## Evidencia anterior del perfil alto

La calibración histórica encontró 41 deltas positivos con promedio 10.317073 y T0 46.235139, con aceptación estimada 0.809812 para el objetivo antiguo 80 %. Esta sigue disponible para comparar, pero no reemplaza la nueva calibración al 25 %.
