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
