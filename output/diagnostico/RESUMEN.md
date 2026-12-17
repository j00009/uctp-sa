# Resumen de diagnóstico — hipótesis altas y medias

## Resultado ejecutivo

Las cuatro dudas principales tienen ahora evidencia directa:

1. El costo incremental fue exacto en C, V, U y E después de 5000 movimientos aleatorios factibles en perfil bajo y medio.
2. T0 calibrado por propuestas factibles quedó en decenas: 4.872542 en bajo y 6.634206 en alto.
3. El presupuesto no explica por sí solo la diferencia: 150 iteraciones por sesión produjo 35.32 % en bajo y 4.98 % en alto con el dato previo.
4. Las máscaras elevaron el benchmark alto de 28.92 a 48.68 iter/s, pero no llegaron a 300 iter/s.

## Tabla hipótesis → evidencia → veredicto

| Hipótesis | Evidencia | Veredicto |
|---|---|---|
| Costo incremental deriva | 5000 movimientos bajo y medio; C/V/U/E coinciden exactamente con costo completo | NO confirmada como causa |
| Perfil bajo 528→511 por incremental | La diferencia no se reproduce con la misma instancia/baseline; las cifras anteriores no conservan una comparación controlada | NO concluible; requiere reaplicar la misma corrida |
| T0=46.235 absurdo | Calibración antigua sobre propuestas válidas no es miles; nueva tasa 25 % da 4.872542 bajo y 6.634206 alto | NO confirmado: la cifra histórica es plausible pero dependía de la implementación anterior |
| A, B y D dan igual | Corridas 500 y 2000 muestran coincidencias; alto corto tuvo 1285 ΔC=0 de 1332 candidatos | Posible convergencia por vecindad estrecha, no demostrada como bug |
| Presupuesto por sesión causa | Bajo 150/sesión=35.32 %; alto 150/sesión=4.98 % en el dato previo | NO explica la diferencia por sí solo |
| Cuello de botella | Máscaras redujeron el benchmark alto de 28.92 a 48.68 iter/s | Mejora real, limitada |
| Movilidad alta | 91.25 % de sesiones con 0–1 destino; pares factibles 3.32 % | Implementar infeasible opt-in |

## Fase A — costo incremental

Test agregado: `test_incremental_cost_components_match_full_after_5000_moves_in_low_and_medium`.

Resultado: coinciden exactamente C, V, U y E en 5000 movimientos para perfiles bajo y medio. La diferencia 528→511 no se atribuye a deriva del incremental sin una comparación controlada con la misma instancia y baseline.

## Fase B — movilidad

| Perfil | Min destinos | Mediana | Máximo | 0–1 destinos | Intercambios factibles |
|---|---:|---:|---:|---:|---:|
| Bajo | 1 | 2 | 6 | 35 % | 6.34 % |
| Alto | 1 | 1 | 2 | 91.25 % | 3.32 % |

Corrida de 2000 iteraciones:

| Perfil | ΔC<0 | ΔC=0 | ΔC>0 | Empeoramientos aceptados | V final |
|---|---:|---:|---:|---:|---:|
| Bajo | 85 | 883 | 371 | 78 | 467 |
| Alto | 15 | 1285 | 32 | 5 | 2995 |

Calibración por tasa objetivo 25 %:

- Bajo: T0=4.872542, 277 deltas positivos.
- Alto: T0=6.634206, 19 deltas positivos.

## Fase C — velocidad y determinismo

Con 500 iteraciones altas:

- Antes de máscaras: 28.92 iter/s.
- Después de máscaras: 48.68 iter/s.

Con 500 iteraciones y tres configuraciones A/B/D:

- 1 worker: a=3078, b=3088, d=3088 ventanas.
- 3 workers: a=3078, b=3088, d=3088 ventanas.
- Cero conflictos duros y discrepancia cero.

## Fase D — modo opt-in

El alto supera el 30 % de sesiones restringidas, por lo que se implementó `--allow-infeasible` con peso 50 por conflicto temporal. El modo por defecto no cambia.

Corrida corta alta: 2000 iteraciones, T0 calibrado 6.634206, 3006 ventanas, reducción 3.499 %, cero conflictos finales y discrepancia cero.

No se ejecutó 36000 porque supera el límite de 10 minutos estimado: aproximadamente 27 minutos a 22.22 iter/s. Tampoco 72000/144000 porque la velocidad no llegó a 300 iter/s.

## Cambios implementados

- Test incremental bajo/medio con 5000 movimientos.
- Máscaras persistentes por estudiante, docente y sala.
- Contadores de propuestas por signo ΔC.
- Calibración por tasa objetivo sobre propuestas factibles.
- `--allow-infeasible` y `--hard-conflict-weight` opt-in.
- FASE_A.md, FASE_B.md, FASE_C.md y FASE_D.md.

## Recomendación siguiente

Repetir perfil alto con 3 semillas y 36000 iteraciones solo después de reservar una ventana mayor de cómputo. Primero elegir una configuración: a como control, una calibración por tasa 25 % y `allow-infeasible` como candidato separado. Reportar siempre `verify_solution`, H=0, `discrepancy=false` y `time_capped=false`.
