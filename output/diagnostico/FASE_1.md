# Fase 1 — Diagnóstico con bitácoras

## Evidencia de perfil bajo

La curva guardada de `low-36k-a-d-20261216-010212`, semilla 2027, configuración a, partiendo de la línea base con 722 ventanas:

| Punto | Mejor V | Reducción |
|---|---:|---:|
| 9.000 (150 por sesión) | 467 | 35.32 % |
| 18.000 (300 por sesión) | 403 | 44.18 % |
| 36.000 final | 409 | 43.35 % |

## Perfil alto, corridas cortas de 2.000 iteraciones

| Configuración | T0 efectivo | L | alfa | niveles completos | final | mejor V |
|---|---:|---:|---:|---:|---:|---:|
| a | 100 en corrido real, bug de metadato corto 0.05 | 200 | 0.42975 | 10 | 0.05 | 2960 |
| b | 46.2351 | 200 | 0.46821 | 10 | 0.05 | 2991 |
| c | 46.2351 | 12.000 | 0.0010814 | 0 | 46.2351 | 2992 |
| d | 46.2351 | 2400 | 0.0010814 | 0 | 46.2351 | 2992 |

La configuración c tiene L=50×240 sesiones, es decir 12.000 iteraciones por nivel. d tiene L=10×240=2400. Con 36.000 iteraciones, c tiene aproximadamente 3 niveles teóricos y d 15; en una corrida corta de 2.000 ambas quedaron sin completar su primer nivel. En el experimento completo d sí finalizó por iteraciones, pero no realizó enfriamiento geométrico completo como b.

## Caída de presupuesto

La hipótesis de presupuesto no quedó demostrada: en perfil bajo ya supera ampliamente el 10 % incluso antes de 9.000 iteraciones. El ratio 150 iteraciones/sesión produce aproximadamente 5 % solo en perfil alto por una sola semilla, pero no hay muestra suficiente para atribuirlo al presupuesto. La diferencia estructural de sesiones y vecindad también es relevante.

## T0 y coincidencia a/b/d

El alto completo produce: a/b/d = 2960 ventanas. b y d tienen T0 calibrado en 46.235139. A usa T0 100; sin embargo, ambas ejecutan 36.000 iteraciones y producen el mismo estado mínimo registrado. Esto puede deberse a convergencia por vecindad/costo; no se confirmó como bug de parámetros. La salida de metadatos corta detectó un defecto de presentación: para no calibrada `initial_temperature` guarda la temperatura final de la ejecución, no el T0 original; el campo `initial_temperature_original=100` sí conserva 100.

Veredicto: **c y d quedan cortadas/casi no enfriadas** en presupuestos menores a su primer nivel. Continúa Fase 2.
