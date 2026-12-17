# Fase D — Arranque frío e infeasible opt-in

## Decisión

La movilidad alta cumple el criterio de activar infeasible: 91.25 % de las sesiones tiene cero o un destino factible desde la línea base.

Se implementó `--allow-infeasible` con peso temporal por conflicto duro `--hard-conflict-weight=50`. Por defecto el comportamiento sigue estrictamente factible. Cuando el modo está activo:

- el costo temporal suma 50 por conflicto duro temporal;
- la mejor solución conservada siempre debe tener H=0;
- el verificador independiente sigue siendo la medida oficial.

## Corrida corta

Perfil alto, semilla 2027, 2000 iteraciones, arranque frío calibrado al 25 %:

- T0=6.634206;
- tasa medida=25 %;
- tiempo=89.99 s;
- 22.22 iter/s;
- ventanas base=3115;
- ventanas SA=3006;
- reducción=3.499 %;
- conflictos duros=0;
- discrepancia=0.

## Límite de corrida

No se ejecutó una corrida oficial de 36000 iteraciones porque excedería el límite indicado de 10 minutos en el entorno observado. A 22.22 iter/s, 36000 tomarían aproximadamente 27 minutos. Tampoco se ejecutaron 72000 ni 144000 porque la velocidad no llegó a 300 iteraciones por segundo.

## Conclusión

La movilidad estrecha y el arranque frío no produjeron más de 10 % en una corrida corta. La modificación no está activada por defecto y necesita más iteraciones o semillas para evaluar su resultado real.
