# Fase 3 — Presupuesto y enfriamiento derivado

## Implementación

Se añadió soporte opt-in al SA:

- `--k-per-session`: establece `N=k×sesiones`.
- `--level-length-sessions`: establece `L=L×sesiones`.
- `calculate_derived_alpha(T0,Tf,N,L)` calcula `alpha=(Tf/T0)^(L/N)`.
- Se conserva el modo explícito previo mediante `temperature`, `alpha`, `L` y `N`.

## Comportamiento

El modo previo queda intacto si no se usan los nuevos parámetros. El modo derivado aplica el presupuesto por sesión y evita que c/d se corten por el primer nivel con presupuestos pequeños.

## Evidencia previa

Para perfil alto:

- c: `L=50×240=12000`, con 36000 iteraciones teóricas hay 3 niveles.
- d: `L=10×240=2400`, con 36000 iteraciones hay 15 niveles.
- En la corrida corta de 2000, ninguna c/d había completado su primer nivel.

## Tests

La suite contiene prueba de que alfa derivado está entre 0 y 1. Se conservan además las pruebas de cálculo de alfa y finalización térmica existente.
