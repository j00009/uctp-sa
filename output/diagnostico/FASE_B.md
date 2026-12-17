# Fase B — Movilidad de la vecindad

## Destinos estáticos desde la línea base

| Perfil | Sesiones | Mínimo | Mediana | Máximo | Sesiones 0–1 destino |
|---|---:|---:|---:|---:|---:|
| Bajo | 60 | 1 | 2 | 6 | 35 % |
| Alto | 240 | 1 | 1 | 2 | 91.25 % |

No hubo sesiones con cero destinos. La movilidad del perfil alto es mucho más estrecha: 219 de 240 sesiones tuvieron uno destino o menos en la línea base.

## Intercambios factibles

Sobre 5000 pares muestreados:

- Bajo: 6.34 % factibles.
- Alto: 3.32 % factibles.

## Corridas de 2000 iteraciones

| Perfil | ΔC<0 | ΔC=0 | ΔC>0 | Empeoramientos aceptados | V final | iter/s |
|---|---:|---:|---:|---:|---:|---:|
| Bajo | 85 | 883 | 371 | 78 | 467 | 273.15 |
| Alto | 15 | 1285 | 32 | 5 | 2995 | 52.38 |

En ambos perfiles el número de propuestas con mejora fue pequeño. En alto, 1285 de 1332 propuestas candidatas fueron iguales y solo 15 mejoraron.

## Calibración T0 por propuestas factibles

| Perfil | T0 objetivo 25 % | Aceptación medida | Deltas positivos |
|---|---:|---:|---:|
| Bajo | 4.872542 | 25.0000 % | 277 |
| Alto | 6.634206 | 25.0000 % | 19 |

T0 no sale en miles. El dato alto es pequeño porque solo 19 de 2000 propuestas factibles tenían ΔC positivo.

## Explicación de a, b y d

T0=100 y T0=46.235 no son necesariamente térmicamente distintos en perfiles con casi todas las propuestas iguales. En la muestra alta corta, la vecindad produjo 1285 ΔC=0 de 1332 propuestas evaluadas. Los resultados pueden coincidir aunque la temperatura inicial cambie: muchas propuestas no alteran el costo y las mejoras positivas son escasas.

La coincidencia anterior a/b/d en 2960 no quedó confirmada como bug de parámetros. Puede ser convergencia por vecindad estrecha y pocos deltas positivos.
