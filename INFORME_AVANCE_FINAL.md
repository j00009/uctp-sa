# Informe de avance — UCTP-SA

**Fecha:** 15 de diciembre de 2026

**Proyecto:** Módulo Integrador II, ECI-324, Universidad Católica del Maule

**Alcance:** estado actual del prototipo UCTP-SA frente a la arquitectura prevista y al objetivo académico vigente.

## 1. Resumen ejecutivo

El prototipo UCTP-SA cuenta actualmente con generación sintética, modelo JSON, verificador independiente, línea base voraz, motor SA con vecindad factible, calibración de temperatura, bitácora y comparación antes/después. La suite contiene **43 pruebas aprobadas**; es necesario leer este resultado como estado actual del repositorio, no como sustituto del experimento científico completo.

El objetivo vigente consiste en reducir al menos 10 % las ventanas por estudiante respecto de la línea base, con cero conflictos duros. La medición final debe usar siempre el verificador independiente.

Un experimento previo sobre cinco semillas oficiales, sin el término de sobrecarga diaria E, obtuvo reducciones superiores al 10 % para las configuraciones disponibles. Sin embargo, no se considera concluyente sobre la superioridad entre configuraciones: la variabilidad entre semillas fue mayor que algunas diferencias observadas y el experimento no incluyó el término E actual ni Wilcoxon. Los datos completos disponibles deben verificarse nuevamente antes de usarse como conclusión definitiva.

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
| Vecindad factible | VERIFICADO | Mover, intercambiar y reasignar sala |
| Auditoría incremental | SIN VERIFICAR | [PENDIENTE: validar ejecución extendida y discrepancia máxima real] |
| Reproducibilidad entre procesos | SIN VERIFICAR | [PENDIENTE: ejecutar y documentar el test subprocess final] |
| Mutaciones del verificador | VERIFICADO | Pruebas específicas de choques y restricciones |
| Experimento a 10 semillas | PENDIENTE | [PENDIENTE: ejecutar las 10 semillas con costo actualizado] |
| Perfil medio | PENDIENTE | [PENDIENTE: resultados de tres semillas] |
| Perfil alto | PENDIENTE | [PENDIENTE: resultado de una semilla] |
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

8. La evaluación incremental permite recalcular solo estudiantes y días afectados. Su derivación debe compararse periódicamente con el costo completo para detectar deriva.

## 6. Resultados experimentales anteriores

### Experimento sin término E

La medición previa, sobre perfil bajo y cinco semillas oficiales, obtuvo:

| Configuración | Promedio | Mínimo | Máximo |
|---|---:|---:|---:|
| (a) T0=100 | 35,14 % | 30,09 % | 45,73 % |
| (b) T0 calibrada | 32,96 % | 27,56 % | 38,75 % |
| (c) T0 calibrada + L=3.000 | 35,93 % | 21,84 % | 49,82 % |

Estas cifras no corresponden al costo actual con E y no deben anunciarse como experimento definitivo.

### Interpretación honesta

- La diferencia entre configuraciones fue menor que la variación observada entre semillas.
- Con cinco semillas no corresponde afirmar que una configuración sea mejor que las demás.
- La calibración de T0 no produjo una ventaja clara sobre el parámetro original en ese experimento.
- El principal avance fue que la vecindad ya proponía movimientos factibles y eliminó descartes duros.
- La configuración (c) tuvo 12 niveles aproximados de temperatura, por lo que su variabilidad puede deberse al número reducido de niveles.
- Falta probar k menor, por ejemplo L=10×sesiones.
- La línea base voraz no optimiza ventanas, por lo que una reducción cercana al 36 % refleja una mejora respecto de una referencia constructiva relativamente débil.

### Wilcoxon anterior

No se puede presentar una prueba significativa con cinco semillas. Para dos muestras pareadas, una diferencia total podría alcanzar p≈0,0625. La tarea restante requiere al menos diez semillas para las comparaciones principales.

## 7. Riesgos y limitaciones

| Riesgo | Evidencia o efecto | Estado |
|---|---|---|
| Apilar clases para reducir ventanas | El SA puede encontrar horarios concentrados | Mitigar con E |
| Deriva del costo incremental | Puede divergir del costo recalculado | Auditoría pendiente |
| Reproducibilidad entre procesos | Sets o recorridos pueden depender de hash | Pendiente de test subprocess completo |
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

- La suite verificable actual contiene **43 pruebas**, según la última ejecución registrada. Esto difiere de documentos antiguos que indican 19 pruebas.
- El experimento oficial anterior contiene cinco semillas y tres configuraciones sin E. No es comparable con el experimento futuro que incluye E.
- Las líneas base históricas 686 y 696 no aparecen como valores únicos oficiales para las semillas nuevas.
- Los resultados con 770→542 desde el testigo y 686→547 desde la línea base son hallazgos de corridas diagnósticas, no réplicas estadísticas.
- El informe debe priorizar el re-experimento con E antes de presentar una conclusión definitiva.
- Los documentos previos que presentan 696 como estado final deben considerarse desactualizados.

## 11. Referencias

- Ceschia, S., Di Gaspero, L., y Schaerf, A. (2012). A local search approach for post-enrollment course timetabling. *Computers & Operations Research, 39*(7), 1615–1624. https://doi.org/10.1016/j.cor.2011.09.014
- Arostegui, M. A., Kadipasaoglu, S. N., y Khumawala, B. M. (2006). An empirical comparison of tabu search, simulated annealing and genetic algorithms for facilities location problems. *International Journal of Production Economics, 103*(2), 742–754.
- Premananda, R. y colaboradores. (2024). Timetabling problems and the effort toward generic algorithms. *IEEE Access*.
- Abdipoor, S. y colaboradores. (2023). Meta-heuristic approaches for university course timetabling. *Intelligent Systems with Applications*.

## 12. Glosario

- **Ventana:** bloque libre entre la primera y última clase de un estudiante en un día.
- **Conflicto duro:** violación que impide considerar factible un horario.
- **Línea base:** solución construida por una heurística simple para comparar contra SA.
- **Solución testigo:** horario factible construido por el generador para demostrar resolubilidad.
- **SA:** Simulated Annealing, algoritmo probabilístico que acepta mejoras y algunos empeoramientos.
- **Verificador:** módulo independiente que recalcula restricciones y ventanas desde los JSON.
- **E:** exceso de clases sobre el tope diario.
- **U:** cantidad de estudiante-día con una sola clase.
- **Wilcoxon:** prueba no paramétrica para comparar muestras pareadas.
