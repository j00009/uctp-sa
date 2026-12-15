# Informe de avance — UCTP-SA

**Fecha:** 14 de diciembre de 2026

**Alcance:** estado verificable del prototipo respecto de la arquitectura definida para el sistema UCTP-SA.

## 1. Resumen ejecutivo

El proyecto dispone de un prototipo ejecutable que integra generación sintética, modelo de dominio, verificador independiente, línea base voraz, motor SA, movimiento factible, comparación y calibración experimental.

El experimento final de cinco semillas quedó completo:

- Semillas oficiales: 2027, 2031, 2037, 2041 y 2053.
- 36.000 iteraciones por configuración.
- Tres configuraciones por semilla.
- Las 15 soluciones finales fueron verificadas con cero conflictos duros.
- La mejor configuración promedio fue (c), con 35,93 % de reducción.
- Todas las configuraciones mantuvieron, en promedio y por mínimo, reducciones superiores al 10 %.
- El criterio del 10 % se cumple.

## 2. Resultados experimentales finales

Las ventanas finales corresponden a `verify_solution` sobre las soluciones JSON, no al costo interno de SA.

| Semilla | Línea base | (a) Ventanas | (a) Reducción | (b) Ventanas | (b) Reducción | (c) Ventanas | (c) Reducción | Conflictos | Discrepancia interno/verificador |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2027 | 722 | 495 | 31,44 % | 523 | 27,56 % | 517 | 28,39 % | 0 | No |
| 2031 | 699 | 481 | 31,19 % | 495 | 29,18 % | 459 | 34,33 % | 0 | No |
| 2037 | 831 | 451 | 45,73 % | 509 | 38,75 % | 455 | 45,25 % | 0 | No |
| 2041 | 719 | 451 | 37,27 % | 483 | 32,82 % | 562 | 21,84 % | 0 | No |
| 2053 | 811 | 567 | 30,09 % | 515 | 36,50 % | 407 | 49,82 % | 0 | No |

Estadísticas finales:

| Configuración | Promedio | Mínimo | Máximo |
|---|---:|---:|---:|
| (a) T0 original | 35,14 % | 30,09 % | 45,73 % |
| (b) T0 calibrada | 32,96 % | 27,56 % | 38,75 % |
| (c) T0 calibrada + L proporcional | 35,93 % | 21,84 % | 49,82 % |

**Veredicto:** CUMPLE.

- Promedio y mínimo de la mejor configuración superan el 10 %.
- Ninguna de las cinco semillas queda bajo el 10 % en cualquiera de las tres configuraciones.
- Todas las soluciones tienen cero conflictos duros.
- No se detectó discrepancia entre las ventanas internas y las ventanas verificadas en las quince ejecuciones.

## 3. Configuraciones del experimento

(a) **Parámetros originales sin calibrar**

- T0 original: 100.
- Alfa fijo del experimento: 0,9584257903.
- L: 200 iteraciones por nivel.
- T_final objetivo: 0,05.

(b) **T0 calibrada**

- Calibración antes de ejecutar: 500 movimientos factibles.
- Delta positivo promedio usado en la fórmula `T0 = delta_promedio / -ln(0,8)`.
- Alfa recalculado para llegar de T0 a T_final durante las 36.000 iteraciones.
- L fijo: 200 iteraciones por nivel.

(c) **T0 calibrada + L proporcional**

- Misma calibración de T0 que (b).
- `L = 50 × número de sesiones`.
- Para el perfil bajo, con 60 sesiones: `L = 3.000` iteraciones por nivel.
- Alfa recalculado a partir de T0, T_final y el número de niveles.

## 4. Línea base oficial

La línea base se construye independientemente de la solución testigo mediante la heurística voraz del prototipo.

Valores oficiales por semilla:

| Semilla | Ventanas línea base |
|---:|---:|
| 2027 | 722 |
| 2031 | 699 |
| 2037 | 831 |
| 2041 | 719 |
| 2053 | 811 |

El porcentaje de reducción se calcula siempre contra el valor oficial de la misma semilla:

```text
reducción = (línea_base_ventanas - ventanas_verificador) / línea_base_ventanas
```

Los valores históricos 686 y 696 correspondieron a otras ejecuciones o versiones. Pueden cambiar por semilla, parámetros del generador, código de la línea base o solución inicial utilizada. No deben mezclarse con las cinco semillas oficiales.

## 5. Estado de la arquitectura

| Componente | Estado | Evidencia |
|---|---|---|
| Generador sintético | Implementado | Instancias reproducibles por semilla y perfiles bajo/medio/alto |
| Modelo de dominio | Implementado | Tipos del dominio y contrato JSON v0.1 |
| Contrato de instancias | Implementado | Instancias, inscripciones, disponibilidad, salas y secciones |
| Solución testigo | Implementado | Certificado independiente de factibilidad del generador |
| Línea base voraz A | Implementado | Construida sin utilizar la solución testigo |
| Verificador independiente | Implementado | Conflictos, aforos, disponibilidad y ventanas desde cero |
| Vecindad factible | Implementado | Mover, intercambiar y reasignar sala |
| Evaluación incremental | Implementado | Ventanas y días con una sola clase por estudiantes afectados |
| Calibración de T0 | Implementado | Fórmula con muestreo de 500 movimientos factibles |
| Alfa y temperatura final | Implementado | Enfriamiento geométrico calculado automáticamente |
| L proporcional | Implementado | `L = k × número de sesiones`, con k configurable |
| Bitácora SA | Implementado | Contadores, curvas, costos, T0, alfa, L y aceptación por nivel |
| Comando `experiment` | Implementado | Tres configuraciones por semilla y resumen reproducible |
| Backend Express | Pendiente | No iniciado |
| Frontend Angular | Pendiente | No iniciado |
| Líneas base estadísticas completas | Pendiente | Sin análisis Wilcoxon ni piloto |

## 6. Estado del motor SA

Implementado:

- Inicialización desde línea base o testigo.
- Mover: cambia día, bloque y sala.
- Intercambiar: permuta las posiciones de dos sesiones.
- Reasignar sala: cambia únicamente la sala.
- Propuestas factibles antes del cálculo de costo.
- Enumeración de destinos factibles para MOVER.
- Validación completa de restricciones duras después de la propuesta.
- Descarte por conflicto duro antes de Metropolis.
- Conservación de la mejor solución.
- Contadores de propuestas, aceptación, rechazo y actualización de `best`.
- Curva de costo actual, costo best y temperatura.
- Término por iteraciones, con segundos como límite de seguridad.
- Guardado de solución, reporte y bitácora por corrida.

Pendiente funcional:

- Recalculo incremental en todo el motor requiere una revisión adicional de rendimiento y consistencia.
- Sensibilidad amplia con valores adicionales de alfa y final temperature.
- Ejecución reproducible completa en perfiles medio y alto.

## 7. Evidencia de calidad

### Pruebas

- Suite final: 19 pruebas aprobadas.
- Se mantienen las pruebas existentes y se agregaron pruebas para calibración, alfa, reproducibilidad, vecindad, reversibilidad y costo incremental.

### Verificador

Las quince soluciones experimentales fueron verificadas mediante `verify_solution`:

- 0 conflictos duros en todas las soluciones.
- 0 discrepancias internas/verificador en las ventanas finales.

### Reproducibilidad

Los archivos completos se conservan bajo:

```text
output/experiments/low/seed-2027/
output/experiments/low/seed-2031/
output/experiments/low/seed-2037/
output/experiments/low/seed-2041/
output/experiments/low/seed-2053/
```

Por semilla y configuración existen:

- `solution.json`.
- `report.json`.
- `seed_summary.json` a nivel de semilla.
- `experiment_summary.json` a nivel del experimento.

## 8. Límites del informe

Este informe demuestra mejora sobre la línea base en cinco semillas sintéticas del perfil bajo bajo las tres configuraciones definidas.

No demuestra todavía:

- Funcionamiento estadístico con perfiles medio y alto.
- 12 instancias completas del proyecto académico.
- 120 corridas totales.
- Prueba de Wilcoxon.
- Línea base B.
- Cambios de estudiantes entre secciones paralelas.
- Datos reales.
- Backend Express.
- Frontend Angular.
- Piloto con usuarios.

## 9. Conclusión final

El prototipo UCTP-SA alcanzó un ciclo completo funcional:

1. Genera una instancia sintética resoluble.
2. Construye una línea base independiente.
3. Ejecuta SA con movimientos factibles.
4. Conserva la mejor solución.
5. Verifica conflictos y ventanas desde cero.
6. Compara tres configuraciones con cinco semillas oficiales.

Resultado final:

- Mejor configuración promedio: (c), T0 calibrada + L proporcional.
- Redución promedio: 35,93 %.
- Mínimo observado en (c): 21,84 %.
- Máximo observado en (c): 49,82 %.
- Conflictos duros: 0 en las quince soluciones finales.
- Sin discrepancia costo interno/verificador en las ventanas finales.
- Veredicto del objetivo del 10 %: CUMPLE.