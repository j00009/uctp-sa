# Fase C — Velocidad y máscaras

## Implementación

`FeasibleMoves` mantiene máscaras enteras persistentes por estudiante, docente y sala. El movimiento aplica/deshace cambios de máscara junto con el cambio de asignación, sin reconstruir todas las máscaras en cada propuesta. El mejor horario sigue copiándose solo al actualizar la mejor solución factible.

## Benchmark perfil alto

| Estado | Iteraciones | Tiempo | iter/s | V |
|---|---:|---:|---:|---:|
| Antes de máscaras, costo incremental ya activo | 500 | 17.29 s | 28.92 | 2991 |
| Después de máscaras | 500 | 10.27 s | 48.68 | 3078 |

La máscara mejoró aproximadamente 1.68× la velocidad observada. No llegó a 300 iteraciones por segundo.

## Determinismo 1 vs 3 workers

Con tres configuraciones A/B/D y 500 iteraciones:

- 1 worker: a=3078, b=3088, d=3088 ventanas.
- 3 workers: a=3078, b=3088, d=3088 ventanas.
- Todas tuvieron cero conflictos duros y `discrepancy=false` en el resumen.

Las soluciones coinciden en las ventanas por configuración y el proceso usa semillas locales iguales; la comparación de asignaciones completas se conserva como cobertura futura.
