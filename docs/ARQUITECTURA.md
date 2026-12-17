# Arquitectura UCTP-SA

## Flujo de datos

`generate` produce instancia y solución testigo. `baseline` construye una solución independiente. `sa` optimiza desde baseline o testigo. `verify` recalcula restricciones y métricas sin importar SA ni movimientos. `compare` combina reportes agregados y por estudiante.

## Validación de restricciones duras

La vecindad intenta construir candidatos factibles antes de aplicarlos, mediante `FeasibleMoves`. Después de aplicar una propuesta, el SA ejecuta explícitamente `_assignment_conflicts(instance, assignments)`. Si queda algún conflicto duro, deshace el movimiento. Por tanto:

- existe filtrado/propuesta previa en `FeasibleMoves`;
- existe validación posterior obligatoria sobre el horario aplicado;
- los movimientos aceptados quedan sin conflictos duros;
- el verificador independiente vuelve a validar el resultado final.

No se agregan validaciones duras al cálculo de costo que sustituyan este flujo.

## Contratos

Todos los documentos v1.0 pasan por Pydantic con `extra="forbid"`. Los documentos v0.1 se migran explícitamente al leer. Las soluciones incluyen identidad de instancia y hash canónico.

## Archivos

Los archivos de salida se escriben temporalmente y se renombran con reemplazo atómico. Los archivos largos no deben escribirse directamente.

## Experimentos

Las ejecuciones nuevas se crean bajo `output/experiments/<nombre-descriptivo>/`, donde el nombre combina perfil, iteraciones efectivas, inicialización, configuraciones y timestamp. `--name` permite personalizar el identificador, que se normaliza y recibe un timestamp para evitar colisiones.

Cada ejecución mantiene la estructura histórica `<raíz>/<perfil>/seed-<semilla>/...` y conserva `experiment_summary.json` sin cambios de esquema. La raíz adicional contiene `experiment_metadata.json`, escrito de forma atómica con estado, parámetros efectivos, duración disponible y referencias Git.

El backend descubre tanto directorios timestamp históricos como directorios descriptivos mediante el contenido existente de `experiment_summary.json`. Los resultados parciales y los layouts agregados históricos siguen siendo compatibles; no se eliminan ni se migran automáticamente.

La migración histórica aprobada renombró únicamente experimentos completos con `experiment_summary.json`. Los directorios parciales y agregados se dejaron intactos. El registro de reversión se conserva en `MIGRACION_RENOMBRADO_EXPERIMENTOS.json`.

## SA incremental y vecindad

`FeasibleMoves` mantiene máscaras enteras persistentes de slots ocupados por estudiante, docente y sala. Al aplicar o deshacer un movimiento, actualiza esas máscaras mediante registro de cambios; no reconstruye todas las máscaras para cada propuesta. Las máscaras permiten comprobar rápidamente los destinos ocupados por recursos, mientras `is_factible` continúa validando la solución completa después de propuestas tentativas.

El costo usado por el SA combina `incremental_window_cost` con auditoría contra `_cost_details`. Una prueba controla 5.000 movimientos aleatorios factibles en perfiles bajo y medio y verifica exactamente C, V, U y E contra el costo completo.

## Arranque frío y modo temporalmente infeasible

Existe calibración opt-in por tasa de aceptación. `calibrate_initial_temperature_acceptance` muestrea propuestas factibles con una semilla propia derivada y usa bisección para aproximar una aceptación objetivo configurable entre 20 % y 30 %.

Cuando `--allow-infeasible` está activo, una propuesta puede aceptar conflictos temporales con `--hard-conflict-weight` (por defecto 50). Este modo no cambia el comportamiento por defecto. El motor conserva solo soluciones con H=0 como mejor solución final y `verify_solution` sigue siendo la medición oficial independiente.
