# Fase A — Equivalencia del costo incremental

## Test agregado

Se agregó `test_incremental_cost_components_match_full_after_5000_moves_in_low_and_medium`. Aplica hasta 5.000 movimientos factibles aleatorios en perfiles bajo y medio y compara, después de cada movimiento aplicado, cuatro componentes:

- `C`: costo completo frente al incremento;
- `V`: ventanas;
- `U`: estudiante-día con una clase;
- `E`: sobrecarga diaria.

## Resultado

`1 passed`: los componentes coinciden exactamente en los movimientos probados de ambos perfiles.

## Veredicto sobre la diferencia 528 → 511

El cambio no se debe a una discrepancia descubierta en el costo incremental. La función ya calculaba los componentes exactos y el test nuevo confirma que no existe deriva en C, V, U ni E. En el dato anterior, 528 corresponde a una corrida histórica y 511 a una corrida posterior que pudo usar otra instancia, semilla o línea base; no basta comparar ventanas aisladas sin conservar el mismo `instance.json`, baseline y parámetros. Además, antes de este análisis el SA ya sustituyó la decisión incremental por `_cost_details` completo en la mayoría del bloque posterior, por lo que el cambio de trayectoria no está probado.

## Determinismo

La prueba existente entre procesos conserva asignaciones, baseline y solución para `PYTHONHASHSEED=0/12345`. El veredicto cuantitativo final se confirma con corridas 1 y 3 workers en Fases B–D.
