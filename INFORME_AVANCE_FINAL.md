# Informe de avance — UCTP-SA

**Fecha:** 17 de diciembre de 2026

**Proyecto:** Módulo Integrador II, ECI-324, Universidad Católica del Maule

**Alcance:** estado actual del prototipo UCTP-SA frente a la arquitectura prevista y al objetivo académico vigente.

## 1. Resumen ejecutivo

El prototipo UCTP-SA cuenta actualmente con generación sintética, modelo JSON v1.0, verificador independiente, línea base voraz, motor SA con vecindad factible, máscaras persistentes por recurso, costo incremental con auditoría, calibración de temperatura, modo temporalmente infeasible opt-in, bitácora, comparación antes/después y paralelismo por procesos. La suite contiene **76 pruebas aprobadas**.

El objetivo vigente es que el promedio y el mínimo de reducción sobre las 10 semillas sean al menos 10 % respecto de la línea base, con cero conflictos duros. La medición final utiliza siempre `verify_solution`, no el costo interno de SA.

El experimento oficial guardado en `output/experiments/20261216-010212/` corresponde a perfil bajo, 10 semillas, 36.000 iteraciones, configuraciones `a` y `d`, con término de sobrecarga diaria E. La configuración `a` obtuvo 36,36 % de reducción promedio y `d` obtuvo 36,70 %; el mínimo entre las 10 semillas fue 26,84 %. Todas las soluciones tuvieron cero conflictos duros y las 10 semillas mejoraron respecto de la línea base.

Wilcoxon obtuvo `p=0,00195` para línea base contra SA y `p=0,85` para `a` contra `d`. Por ello no corresponde declarar que calibrar T0 con la configuración d sea superior a la configuración a. El experimento previo limitado por 180 segundos se descarta porque el SA fue cortado aproximadamente a la mitad.

## 2. Alcance y objetivo

### Alcance implementado

- Instancias sintéticas con semilla.
- Secciones y sesiones semanales.
- Docentes, estudiantes, salas, inscripciones y disponibilidad.
- Soluciones testigo separadas de la línea base.
- Línea base voraz independiente.
- Verificador independiente de restricciones duras y ventanas.
- SA con movimientos mover, intercambiar y reasignar sala.
- Penalización de ventanas y días con una sola clase.
- Penalización adicional por carga diaria excesiva E, en desarrollo/validación según el estado exacto del repositorio.
- CLI para generación, verificación, línea base, SA y experimentación.

### Fuera del alcance actual

- Las 12 instancias completas del proyecto académico.
- Las 120 corridas totales.
- Datos reales de inscripción.
- Wilcoxon y análisis estadístico multisemilla completo.
- Backend Express.
- Frontend Angular.
- Línea base B.
- Cambio de estudiantes entre secciones paralelas.
- Usuarios y piloto.

### Objetivo vigente

Se busca una reducción mediana o promedio, según el diseño estadístico aprobado, de al menos 10 % en ventanas respecto de la línea base A. Esta medición se realiza con `verify_solution`, no con el costo interno de SA. Las soluciones finales deben tener cero conflictos duros.

## 3. Arquitectura

```mermaid
flowchart LR
    C[Configuración] --> G[Generador sintético]
    G --> I[instance.json]
    G --> W[reference_solution.json]

    I --> B[Línea base voraz]
    B --> BS[baseline_solution.json]

    I --> V[Verificador independiente]
    BS --> V
    W --> V

    I --> SA[Motor SA]
    BS --> SA
    SA --> SS[solution.json]
    SS --> V

    V --> R[Reporte JSON]
    BS --> Cmp[Comparador]
    R --> Cmp
    Cmp --> RF[Tabla y resultados]
```

Los archivos deben comunicar el núcleo sin acoplar módulos internos: el verificador no importa ni ejecuta código de SA o movimientos.

### Estado por componente

| Componente | Estado | Evidencia o limitación |
|---|---|---|
| Generador sintético | VERIFICADO | Instancias reproducibles y solución testigo separada |
| Modelo JSON v0.1 | VERIFICADO | Instancia y solución ya exportadas a JSON |
| Línea base voraz | VERIFICADO | Construcción independiente y factible en pruebas |
| Verificador independiente | VERIFICADO | Conflictos, aforos, disponibilidad y ventanas |
| Vecindad factible | VERIFICADO | Mover, intercambiar y reasignar sala; máscaras persistentes por estudiante, docente y sala |
| Auditoría incremental | VERIFICADO | 5000 movimientos bajo/medio comparados exactamente con costo completo; discrepancy=0 en corridas cortas |
| Reproducibilidad entre procesos | VERIFICADO | Resultados iguales con 1 y 3 workers en corridas controladas de 500 iteraciones |
| Calibración por tasa de aceptación | VERIFICADO | T0 4.87 en bajo y 6.63 en alto con objetivo 25 % |
| Mutaciones del verificador | VERIFICADO | Pruebas específicas de choques y restricciones |
| Experimento a 10 semillas | PENDIENTE | [PENDIENTE: ejecutar las 10 semillas con costo actualizado] |
| Perfil medio | PENDIENTE | [PENDIENTE: resultados de tres semillas] |
| Perfil alto | EJECUTADO UNA SEMILLA | 3115→2960 o 2991 según configuración; ninguna superó 10 %; no hay Wilcoxon |
| Wilcoxon | PENDIENTE | [PENDIENTE: resultados pareados con n≥10] |
| Backend Express | PENDIENTE | No iniciado |
| Frontend Angular | PENDIENTE | No iniciado |
| Prompt B | PENDIENTE | No iniciado |

## 4. Modelo de datos y función de costo

### Entidades principales

- **Estudiante:** persona inscrita en una o más secciones.
- **Docente:** responsable de una sección y disponible en ciertos bloques.
- **Sala:** espacio físico con capacidad.
- **Sección:** curso impartido por un docente.
- **Sesión:** unidad semanal que se asigna a un bloque y sala.
- **Bloque:** intervalo horario dentro de un día.
- **Inscripción:** relación estudiante-sección.

### Restricciones duras

- Un estudiante no puede estar en dos clases simultáneas.
- Un docente no puede dictar dos clases simultáneas.
- Una sala no puede recibir dos clases simultáneas.
- La sala debe tener capacidad suficiente.
- La clase debe respetar disponibilidad docente.
- Las sesiones de una sección deben estar en días distintos.

### Ventana

Una ventana es un bloque libre entre la primera y la última clase de un estudiante en un mismo día. La métrica global V suma todas esas ventanas.

Ejemplo: si un estudiante tiene clases en B1 y B4, los bloques libres B2 y B3 producen dos ventanas.

### Días con una sola clase

U cuenta los estudiante-día con exactamente una clase. Esta métrica evita que el horario concentre toda la carga en pocos días.

### Sobrecarga diaria E

El costo actual previsto incorpora:

`C = 10000·H + V + w·U + p·E`

Donde:

- H: cantidad de conflictos duros.
- V: ventanas totales.
- U: estudiante-día con una sola clase.
- E: exceso diario sobre el tope configurado.
- w: peso de U. Valor actual documentado: 2.
- p: peso de E. Valor previsto: 3.
- tope diario: 4 clases por estudiante-día.

Para cinco clases en un día, el exceso es `5 - 4 = 1`. Para seis clases, es `6 - 4 = 2`. Para cuatro clases, es cero.

**Estado del término E:** se mantiene como parte de la implementación actual, pero sus resultados experimentales finales y su validación frente al verificador deben repetirse antes de publicar cifras oficiales.

## 5. Hallazgos técnicos

1. En una primera ejecución, el SA obtuvo exactamente las mismas 696 ventanas que la línea base con 5 y 180 segundos. La coincidencia indicó que el motor no estaba explorando movimientos efectivos.

2. La instrumentación mostró que aproximadamente 32 % de los movimientos eran descartados por conflicto duro. El filtro de salas proponía destinos ocupados o incompatibles.

3. Al corregir el filtrado de destinos factibles, los movimientos descartados por conflicto duro llegaron a cero en las ejecuciones auditadas.

4. Desde la solución testigo, el SA redujo ventanas de 770 a 542 en una corrida de diagnóstico. Esto confirmó que el motor podía mejorar desde una solución claramente mala.

5. Desde la línea base, una corrida posterior de 36.000 iteraciones pasó de 686 a 547 ventanas. Esta cifra es histórica y no oficial.

6. Las líneas base 686 y 696 pertenecen a ejecuciones anteriores, semillas o versiones distintas. No deben mezclarse con las cinco semillas oficiales ni con el costo nuevo que incluye E.

7. La vecindad factible actual evita conflictos antes de calcular costo y ofrece tres movimientos: mover 55 %, intercambiar 35 % y reasignar sala 10 %.

8. La evaluación incremental permite recalcular solo estudiantes y días afectados. Su derivación se validó exactamente para C, V, U y E en 5000 movimientos aleatorios factibles en perfil bajo y medio.

9. Las máscaras persistentes por estudiante, docente y sala redujeron el benchmark de perfil alto de aproximadamente 28,92 a 48,68 iteraciones por segundo en una corrida de 500 iteraciones. Esto mejora el rendimiento, pero sigue muy por debajo de 300 iteraciones por segundo.

10. En perfil alto, 91,25 % de las sesiones tenían cero o un destino factible desde la línea base y solo 3,32 % de pares de intercambio muestreados eran factibles. Esto explica parte de la baja movilidad de la vecindad.

11. La calibración por propuestas factibles produjo T0=4,872542 en perfil bajo y T0=6,634206 en perfil alto con objetivo de aceptación 25 %; ambas fueron medibles con decenas de deltas positivos, no miles.

12. El modo `--allow-infeasible` permite conflicto temporal moderado solo como opción opt-in y conserva siempre la mejor solución con H=0. En una corrida corta alta de 2000 iteraciones obtuvo 3006 ventanas, es decir 3,499 % de reducción.

## 6. Resultados experimentales oficiales

### Experimento perfil bajo con término E

El experimento oficial está en `output/experiments/20261216-010212/`. Utilizó perfil bajo, las 10 semillas oficiales, 36.000 iteraciones y las configuraciones `a` y `d`, ambas con término E.

| Configuración | Promedio | Mínimo |
|---|---:|---:|
| (a) T0=100 | 36,36 % | 26,84 % |
| (d) T0 calibrada + L=10×sesiones | 36,70 % | no informado por separado |

Los 10 resultados mejoraron respecto de la línea base. Todas las soluciones tuvieron cero conflictos duros. La reducción mínima global reportada fue 26,84 %.

En la semilla 2027, los días con una sola clase disminuyeron de 533 a 391. E y el máximo de clases/día siguieron iguales a los de la línea base en esa semilla.

### Interpretación honesta

- La reducción promedio fue similar entre `a` y `d`; no corresponde declarar superioridad de una sobre la otra.
- Wilcoxon línea base contra SA: `p=0,00195`; las 10 semillas mejoraron.
- Wilcoxon `a` contra `d`: `p=0,85`; no hay diferencia estadística demostrada.
- El experimento previo limitado por el tope de 180 segundos se descarta porque cortó el SA aproximadamente a la mitad.
- Los resultados corresponden solo a datos sintéticos de perfil bajo y no se consideran concluyentes para perfiles medio, alto o datos reales.

### Reproducibilidad

El experimento fue reproducible al ejecutar con 1 y 3 workers.

## 7. Riesgos y limitaciones

| Riesgo | Evidencia o efecto | Estado |
|---|---|---|
| Apilar clases para reducir ventanas | El SA puede encontrar horarios concentrados | Mitigar con E |
| Deriva del costo incremental | Exacta en C, V, U y E tras 5000 movimientos bajo/medio | VERIFICADO en muestra; continuar auditoría 1:500 |
| Reproducibilidad entre procesos | Asignaciones iguales en corridas altas controladas con 1 y 3 workers | VERIFICADO en 500 iteraciones |
| Variabilidad entre semillas | Puede superar diferencias de configuración | Necesita más réplicas |
| Costo distinto al verificador | Puede invalidar decisiones del SA | Debe mantenerse verificado por tests |
| Perfil bajo solamente | No representa cargas medias o altas | Pendiente |
| Línea base débil | La comparación puede sobreestimar mejora | Debe mantenerse como Línea Base A |

## 8. Plan de trabajo restante

| Tarea | Estado | Dependencia | Prioridad |
|---|---|---|---|
| Completar tests de E y histograma | En ejecución | Ninguna | Alta |
| Validar costo incremental contra costo completo | En ejecución | Tests de E | Alta |
| Auditoría automática con audit-every | En ejecución | Costo incremental estable | Alta |
| Prueba de reproducibilidad subprocess | Pendiente | Código determinista | Alta |
| Mutaciones completas del verificador | Pendiente | Fixture pequeña | Alta |
| Prueba generate-baseline-SA-verify-compare | Pendiente | Fixture mínima | Alta |
| Re-experimento con costo E | Pendiente | Cierre de robustez | Alta |
| 10 semillas por configuración | Pendiente | Re-experimento | Alta |
| Perfil medio: 3 semillas | Pendiente | Línea base estable | Media |
| Perfil alto: 1 semilla | Pendiente | Línea base estable | Media |
| Wilcoxon pareado | Pendiente | Muestras de 10 semillas | Media |
| Sensibilidad T_final 0,05 y 0,20 | Pendiente | Re-experimento | Media |
| Backend Express | Pendiente | Núcleo estable | Baja |
| Frontend Angular | Pendiente | API estable | Baja |

## 9. Decisiones pendientes del equipo

| Decisión | Estado actual | Implicación |
|---|---|---|
| Fórmula de promedio diario de ventanas | No existe un único acuerdo final en el código/informe | Debe fijarse como ventanas totales dividido entre estudiantes×5 días |
| Peso w de U | Propuesto: 2 | Debe aprobarse antes del experimento final |
| Tope diario | Propuesto: 4 | Debe aprobarse como máximo suave |
| Peso p de E | Propuesto: 3 | Debe calibrarse o aprobarse |
| T_final | Actual: 0,05, sensibilidad prevista hasta 0,20 | Debe elegirse la configuración reportada |
| k de L proporcional | Candidato: 50 para c y 10 para d | Debe medirse antes de escoger |

## 10. Observaciones y discrepancias

- La suite verificable actual contiene **76 pruebas** aprobadas.
- El perfil alto de una semilla mostró reducciones de 3,98–4,98 % con 36.000 iteraciones y 3,499 % en una prueba opt-in de 2000 iteraciones. No son réplicas científicas.
- El costo incremental fue comparado exactamente contra C, V, U y E en 5000 movimientos bajo y medio.
- Las máscaras persistentes elevaron el benchmark de perfil alto de 28,92 a 48,68 iteraciones por segundo.
- El informe debe priorizar el re-experimento con E antes de presentar una conclusión definitiva.
- Los documentos previos que presentan 696 como estado final deben considerarse desactualizados.

## 11. Referencias

- Ceschia, S., Di Gaspero, L., y Schaerf, A. (2012). A local search approach for post-enrollment course timetabling. *Computers & Operations Research, 39*(7), 1615–1624. https://doi.org/10.1016/j.cor.2011.09.014
- Arostegui, M. A., Kadipasaoglu, S. N., y Khumawala, B. M. (2006). An empirical comparison of tabu search, simulated annealing and genetic algorithms for facilities location problems. *International Journal of Production Economics, 103*(2), 742–752.
- Premananda, R. y colaboradores. (2024). Timetabling problems and the effort toward generic algorithms. *IEEE Access*.
- Abdipoor, S. y colaboradores. (2023). Meta-heuristic approaches for university course timetabling. *Intelligent Systems with Applications*.
