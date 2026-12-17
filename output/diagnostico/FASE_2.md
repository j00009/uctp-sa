# Fase 2 — Perfilado y vecindad

## Perfil antes

El perfil directo de 500 iteraciones altas mostró:

- `_cost_details`: 667 llamadas, 22.747 s acumulados.
- `_windows`: 1000 llamadas, 14.124 s acumulados.
- `incremental_window_cost`: 15.477 s acumulados.
- `_assignment_conflicts`: 7.538 s acumulados.
- `daily_overload_metrics`: 15.533 s acumulados.
- `move`: 10.969 s acumulados.
- `is_factible`: 1.926 s acumulados.

La generación/costo completo concentra más del 50 % del tiempo. Se implementó el arreglo más barato:

- El SA decide con `incremental_window_cost` directamente.
- Ya no ejecuta `_cost_details` completo después de cada aceptación o rechazo.
- `_cost_details` queda como auditoría periódica y `audit_every` sigue disponible.
- Los contadores y el mejor estado mantienen la semántica original.

## Benchmark después

Una corrida directa de 500 iteraciones altas produjo:

- 500 iteraciones en 17.29 s.
- 28.92 iteraciones/s.
- V final 2991 en esa muestra.

La misma corrida corta con la configuración anterior llegó a aproximadamente 22 iteraciones/s en el diagnóstico de 2000 iteraciones. La comparación no es un benchmark formal de 500 contra 500 bajo el mismo hardware y perfil, pero indica una mejora de velocidad práctica.

## Determinismo y trayectoria

- La suite existente pasó con 74 pruebas.
- La prueba de costo incremental sigue pasando.
- El perfil bajo de 500 iteraciones cambió de 528 a 511 ventanas respecto de una corrida histórica previa. Por tanto, la ruta incremental no garantiza la misma solución si el costo incremental aportaba una aproximación distinta en esta instancia.
- **Decisión documentada:** no declarar reproducibilidad de solución antes de una comparación con 1 y 3 workers y con auditoría activada.

## Próximo paso

Se mantiene el costo incremental como ruta principal. La mejora de vecindad con máscaras enteras quedó como optimización posterior, pero no es imprescindible para continuar con fases 3 y 4.
