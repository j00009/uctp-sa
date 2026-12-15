# Diagnóstico de Simulated Annealing

## Configuración comparada

Ambas corridas utilizaron:

- Misma instancia: perfil bajo, semilla 1001.
- Misma semilla SA: 101.
- 36.000 iteraciones máximas.
- 180 segundos como tope de seguridad.
- Curva cada 200 iteraciones.
- Penalización `w = 2`.

## Resultados

| Métrica | Inicialización witness | Inicialización baseline |
|---|---:|---:|
| Ventanas iniciales | 770 | 686 |
| Ventanas finales verificadas | 542 | 547 |
| Reducción de ventanas | 228 | 139 |
| Costo inicial interno | 1844 | 1858 |
| Costo final/best interno | 1548 | 1615 |
| Iteraciones ejecutadas | 36000 | 36000 |
| Tiempo | 70,243 s | 51,095 s |
| Conflictos duros | 0 | 0 |

Los archivos de evidencia están en:

- `output/diagnostic/witness.json`
- `output/diagnostic/witness_report.json`
- `output/diagnostic/baseline.json`
- `output/diagnostic/baseline_report.json`

## Contadores

### Desde testigo

- Movimientos propuestos: 22.226.
- Movimientos descartados por conflicto duro: 0.
- Aceptados que mejoran: 45.
- Aceptados que empeoran: 21.
- Aceptados iguales: 8.
- Rechazados por Metropolis: 22.152.
- Actualizaciones de `best`: 29.

### Desde línea base

- Movimientos propuestos: 16.717.
- Movimientos descartados por conflicto duro: 0.
- Aceptados que mejoran: 37.
- Aceptados que empeoran: 24.
- Aceptados iguales: 3.
- Rechazados por Metropolis: 16.653.
- Actualizaciones de `best`: 25.

## Consistencia de costos

Se agregó una prueba que ejecuta 20 soluciones factibles aleatorias basadas en semillas distintas y compara:

```python
cost_interno_windows == ventanas_del_verificador
```

Las 20 soluciones coincidieron. Por tanto, el cálculo interno de ventanas no explica la ausencia previa de mejora; su implementación coincide con el verificador.

## Diagnóstico

La causa más probable del resultado anterior de 696 ventanas estable fue el generador de movimientos y la evaluación de candidatos:

- Las propuestas podían incluir una combinación de sala/día/bloque conflictiva con una sesión ya asignada.
- El filtro de salas no comprobaba correctamente el slot ocupado cuando se elegía la sala actual.
- Eso llevaba a grandes cantidades de candidatos evaluados como soluciones con conflictos duros y posteriores rechazos.

Después de corregir el filtrado de salas:

- Los descartes por conflicto duro llegaron a cero.
- Los movimientos factibles se aceptaron o rechazaron por el criterio de costo/Metropolis.
- Desde el testigo, las ventanas bajaron claramente de 770 a 542.
- Desde la línea base, las ventanas bajaron de 686 a 547.

La prueba desde el testigo confirma que el SA puede modificar realmente el horario y reducir ventanas. La diferencia entre inicializaciones es esperable: el testigo está más alejado y permite una mejora mayor en esta corrida.

## Próximo diagnóstico recomendado

No se debe cambiar todavía el algoritmo por un supuesto bug. El siguiente paso es:

1. Implementar el intercambio de dos sesiones.
2. Comparar varias semillas con 36.000 iteraciones.
3. Comprobar sensibilidad de `alpha` y `w`.
4. Medir mediana y porcentaje de mejora sobre la línea base.
