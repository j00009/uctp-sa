# Resumen del diagnóstico — perfil alto

## Resultado ejecutivo

El perfil alto semilla 2027 redujo ventanas de 3115 a 2960 con `a/b/d` y a 2991 con `c`, es decir 3.98–4.98 %. Ninguna configuración alcanzó 10 %. La reducción baja no quedó atribuida a una sola causa confirmada.

## Tabla causa → evidencia → decisión

| Causa candidata | Evidencia | Decisión |
|---|---|---|
| Presupuesto por sesión | Bajo, semilla 2027, alcanza 35.32 % a 9000 iteraciones/150 por sesión. Alto usa 150 por sesión con 36.000 iteraciones y 240 sesiones | Presupuesto insuficiente no confirmado como causa única |
| Enfriamiento cortado | c/d no completan nivel en 2000; d L=2400, c L=12000 | Implementar presupuesto/alpha derivado opt-in |
| T0 demasiado caliente | T0 histórico 46.235 para b/d frente a 100 para a; a/b/d coinciden en 2960 | Implementar calibración por tasa objetivo del 20–30 % |
| Vecindad/costo | El perfil usa 28.9k funciones durante costo/ventanas/E; más del 50 % está en costo/vecindad | Usar costo incremental como ruta principal |
| Movimientos dirigidos | No se llegó a 10 % con k=600 en el dato disponible | NO implementar en esta fase |

## Rendimiento antes y después

| Medición | Antes | Después |
|---|---:|---:|
| 500 iteraciones altas, corto | aproximado 22–23 iter/s | 28.92 iter/s |
| Tiempo 500 iteraciones altas | no hay una medición wall-clock antes equivalente | 17.29 s |
| Perfil bajo 500 histórico | 528 ventanas | 511 ventanas tras refactor |
| Conflictos duros | 0 | 0 |

La comparación formal antes/después requiere repetir bajo los mismos parámetros y guardar tiempos. El perfil bajo cambió su solución final, por lo que la trayectoria no se declara exactamente idéntica.

## Reducción por presupuesto

| Experimento | k efectivo | V base | Mejor V | Reducción |
|---|---:|---:|---:|---:|
| Perfil bajo 2027 a | 150 | 722 | 467 | 35.32 % |
| Perfil bajo 2027 a | 300 | 722 | 403 | 44.18 % |
| Perfil bajo 2027 a | 600 | 722 | 409 | 43.35 % |
| Perfil alto 2027 a | 150 | 3115 | 2960 | 4.98 % |
| Perfil alto 2027 c | 150 | 3115 | 2991 | 3.98 % |
| Perfil alto 2027 d | 150 | 3115 | 2960 | 4.98 % |

## Cambios implementados

- Refactor: decisión con costo incremental y auditoría completa conservada.
- Nuevo alfa derivado por `N` y `L`.
- Nuevo modo `--k-per-session` y `--level-length-sessions`.
- Nueva calibración por tasa objetivo con RNG propio derivado de semilla.
- Nuevas opciones `--acceptance-target`, por defecto desactivadas.
- Reporte de `time_capped` en metadatos SA.
- Pruebas nuevas para alfa derivado y tasa objetivo.

## Riesgos

- La corrida baja posterior al refactor produjo una solución distinta y debe verificarse con 1 y 3 workers.
- El cálculo incremental ya tenía pruebas pequeñas, pero no demuestra equivalencia en miles de movimientos altos.
- La calibración por 2000 propuestas no fue ejecutada todavía en el perfil alto completo.
- La vecindad usa estructuras no mantenidas; el recálculo completo por auditoría sigue siendo la fuente de seguridad.

## Recomendación

Correr primero una muestra de 3 semillas altas con:

- k=600;
- tasa de aceptación 0.25;
- `audit-every=500` o 100;
- comparaciones `a`, `b` y `d`, sin c si la prueba inicial confirma que su longitud larga corta la ejecución.

No mezclar esta recomendación con el experimento oficial anterior. El próximo paso científico debe reportar `time_capped=false`, `discrepancy=false` y resultados independientes de `verify_solution`.
