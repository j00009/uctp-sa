# Análisis profundo de `uctp-sa`

## 1. Propósito y alcance del sistema

`uctp-sa` es un prototipo Python para generación sintética, resolución heurística y comparación de horarios universitarios UCTP.

Las entradas principales son:

- Perfil: `low`, `medium`, `high` o `custom`.
- Semilla de generación y semilla SA.
- Grilla configurable de días y bloques.
- Línea base o solución testigo como inicialización.
- Iteraciones, tiempo máximo, pesos y configuraciones SA.

Las entidades se leen en `src/uctp_sa/domain.py`, función `parse_instance`; los perfiles están en `src/uctp_sa/config.py`, función `config_from_profile`.

Los perfiles implementados son:

- Bajo: 30 secciones, 300 estudiantes, 15 docentes y 10 salas.
- Medio: 75 secciones, 750 estudiantes, 35 docentes y 20 salas.
- Alto: 120 secciones, 1200 estudiantes, 55 docentes y 30 salas.

El generador crea dos sesiones por sección por defecto, según `GeneratorConfig.sessions_per_section` en `src/uctp_sa/config.py`.

La salida principal está formada por:

- Instancia JSON.
- Solución testigo.
- Línea base voraz.
- Solución SA.
- Reporte independiente.
- Reporte por estudiante.
- Comparación antes/después.
- Bitácora.
- Resumen multisemilla.

La creación ocurre en `src/uctp_sa/generator.py`, `generate_instance`; el flujo CLI está en `src/uctp_sa/cli.py`, `build_parser` y `_run`.

El alcance real no incluye datos reales ni las 120 ejecuciones académicas históricamente planeadas. Esto se declara en `README.md`, sección **Alcance real**, y coincide con el estado actual de los experimentos disponibles.

## 2. Arquitectura y módulos

### 2.1 Componentes principales

| Componente | Responsabilidad real | Ubicación |
|---|---|---|
| Modelo de dominio | Entidades y validación manual | `src/uctp_sa/domain.py` |
| Generador | Instancias sintéticas y testigo | `src/uctp_sa/generator.py` |
| Línea base | Construcción factible voraz | `src/uctp_sa/baseline.py` |
| SA | Optimización con vecindad probabilista | `src/uctp_sa/sa.py` |
| Vecindad | Destinos, movimientos y máscaras | `src/uctp_sa/moves.py` |
| Verificador | Conflictos y métricas desde cero | `src/uctp_sa/verifier.py` |
| Contratos | Pydantic, migración y JSON Schema | `src/uctp_sa/contracts/` |
| Experimentos | Paralelismo y agregación | `src/uctp_sa/experiment.py` |
| Comparación | Diferencias antes/después | `src/uctp_sa/comparison.py` |
| API | Servir y ejecutar trabajos | `backend/src/server.ts` |
| Experimentos web | Listar resumen y comparación JSON | `backend/src/experiments.ts` |
| Angular | Interfaces de instancias, trabajos y resultados | `frontend/src/app/` |

### 2.2 Flujo punta a punta

```mermaid
flowchart LR
    CLI[CLI / Express] --> G[Generador]
    G --> I[instance.json]
    G --> W[reference_solution.json]
    I --> B[Línea base]
    B --> BS[baseline_solution.json]
    I --> SA[SA]
    BS --> SA
    SA --> S[solution.json]
    I --> V[Verificador independiente]
    BS --> V
    S --> V
    V --> R[report.json]
    BS --> C[Comparador]
    R --> C
    C --> O[comparison.json]
    EXP[output/experiments] --> API[Express]
    API --> ANG[Angular]
```

La independencia principal es que `verify_solution`, en `src/uctp_sa/verifier.py`, importa dominio, contratos y configuración, pero no importa `src/uctp_sa/sa.py` ni `src/uctp_sa/moves.py`.

### 2.3 Persistencia

El programa usa principalmente JSON:

- Python escribe con archivo temporal, `fsync` y `os.replace` en `atomic_write_json`, `src/uctp_sa/contracts/io.py`.
- Las soluciones agregan `instance_id` e `instance_sha256` en `add_solution_identity`, `src/uctp_sa/contracts/io.py`.
- El hash usa JSON canónico con claves ordenadas y separadores compactos en `canonical_json_hash`, `src/uctp_sa/contracts/io.py`.
- Los metadatos Git se obtienen en `build_bitacora`, `src/uctp_sa/traceability.py`.
- Express mantiene instancias y trabajos en `backend/data/store.json`, cargado y guardado desde `backend/src/server.ts`.
- Los trabajos persistentes se crean bajo `backend/data/instances/` y `backend/data/jobs/`.

### 2.4 Backend y frontend

Express expone rutas como:

- `/api/v1/instances`.
- `/api/v1/jobs`.
- `/api/v1/jobs/baseline`.
- `/api/v1/jobs/sa`.
- `/api/v1/jobs/:jobId/verify`.
- `/api/v1/compare`.
- `/api/v1/experiments`.
- `/api/v1/experiments/summary`.
- `/api/v1/experiments/compare`.

Las rutas están en `backend/src/server.ts` y `backend/src/experiments.ts`.

Angular consume la API mediante `UctpApiService`, `frontend/src/app/core/services/uctp-api.service.ts`, y presenta experimentos en `frontend/src/app/features/experiments/experiments-page.component.ts`.

## 3. Estructuras de datos

### 3.1 Dataclasses principales

Definidas en `src/uctp_sa/domain.py`:

- `TimeBlock`: `id`, `start`, `end`.
- `Grid`: `days`, `time_blocks`.
- `Student`: `id`.
- `Teacher`: `id`.
- `Room`: `id`, `capacity`.
- `Section`: `id`, `teacher_id`, `capacity`, `enrolled_count`.
- `Session`: `id`, `section_id`, `session_number`.
- `Enrollment`: `student_id`, `section_id`.
- `TeacherAvailability`: `teacher_id`, `day`, `block_id`.
- `Assignment`: sesión, sección, docente, día, bloque y sala.

La representación efectiva entre módulos usa principalmente diccionarios JSON, no directamente las dataclasses. Las dataclasses forman el parser manual de `parse_instance` y `parse_solution`.

### 3.2 Diccionarios

Se usan para:

- Secciones por `section_id`.
- Sesiones por `session_id`.
- Docentes y salas por identificador.
- Inscripciones por sección.
- Horarios ocupados por estudiante y día.
- Propietarios de recursos en reparación de línea base.

El acceso promedio por clave es promedio constante en Python, porque son tablas hash. `NO ESPECIFICADO EN EL PROYECTO` una clase de complejidad formal de colisiones o garantías teóricas del runtime.

### 3.3 Conjuntos

Representan pertenencia sin duplicados:

- Docente ocupado.
- Sala ocupada.
- Estudiante ocupado.
- Disponibilidad docente.
- Días usados por una sección.
- Sesiones observadas en el verificador.

Ubicaciones:

- `build_greedy_baseline`, `src/uctp_sa/baseline.py`.
- `FeasibleMoves.is_factible`, `src/uctp_sa/moves.py`.
- `verify_solution`, `src/uctp_sa/verifier.py`.

### 3.4 Listas

Se usan para:

- Estudiantes, docentes, salas y sesiones.
- Destinos candidatos.
- Cola de reparación.
- Curvas de temperatura/costo.
- Pares por nivel.
- Resultados por semilla.

### 3.5 Máscaras de slots

La implementación actual de `FeasibleMoves` mantiene:

- `student_masks: dict[str, int]`.
- `teacher_masks: dict[str, int]`.
- `room_masks: dict[str, int]`.

Cada entero representa una cuadrícula día × bloque. Un bit corresponde a un slot.

La construcción y actualización están en:

- `_rebuild_masks`.
- `_add_assignment`.
- `_remove_assignment`.
- `apply`.
- `undo`.

Ubicación: `src/uctp_sa/moves.py`.

Las máscaras se usan principalmente al generar movimiento `move`, descontando el propio slot y filtrando destinos ocupados por docente, estudiantes y salas.

`NO ESPECIFICADO EN EL PROYECTO` una forma bit-a-bit separada para intercambiar sesiones o una máscara vectorizada con bibliotecas externas.

### 3.6 Grafo implícito

El proyecto no implementa una clase `Graph`, matriz de adyacencia o biblioteca de grafos.

La estructura de conflictos es implícita:

- Dos sesiones pueden compartir estudiante.
- Dos sesiones pueden compartir docente.
- Dos sesiones pueden compartir sala y horario.

Los conflictos se representan mediante conjuntos de claves como:

- `(student_id, day, block_id)`.
- `(teacher_id, day, block_id)`.
- `(room_id, day, block_id)`.

### 3.7 Persistencia experimental

Los resultados usan una jerarquía:

```text
output/experiments/<run>/<perfil>/seed-<semilla>/<configuración>/
```

Archivos relevantes:

- `experiment_metadata.json`.
- `experiment_summary.json`.
- `seed_summary.json`.
- `instance.json`.
- `baseline_solution.json`.
- `baseline_report.json`.
- `solution.json`.
- `report.json`.

## 4. Algoritmia y flujo lógico

### 4.1 Generador

`generate_instance`, `src/uctp_sa/generator.py`, sigue este flujo:

1. Normaliza perfil y parámetros.
2. Usa `Random(cfg.seed)`.
3. Crea docentes.
4. Crea salas con capacidad aleatoria 40, 50 o 60.
5. Crea secciones con capacidad aleatoria 20, 25, 30, 35 o 40.
6. Crea dos sesiones por sección.
7. Genera disponibilidad docente con probabilidad `availability_ratio`.
8. Construye una solución testigo.
9. Si falla, completa toda la disponibilidad y reintenta.
10. Si sigue fallando, lanza `GenerationError`.
11. Genera estudiantes e inscripciones evitando choques contra la testigo.
12. Agrega estudiantes compatibles a secciones vacías cuando sea posible.
13. Registra `enrolled_count` real.

La testigo se construye en `_build_feasible_schedule`, dentro de `generator.py`.

NO ESPECIFICADO EN EL PROYECTO:

- Garantía probabilística de que la instancia tenga un número fijo de inscripciones por sección.
- Algoritmo global para maximizar matrículas.
- Garantía de que todos los perfiles tengan una testigo sin fallback.

### 4.2 Línea base voraz

`build_greedy_baseline`, `src/uctp_sa/baseline.py`, implementa:

- MRV: elegir la sección con menor dominio o menor cantidad de pares posibles.
- LCV: ordenar candidatos según demanda futura de otros docentes y bloques.
- Backtracking limitado.
- Reinicios máximos.
- Reparación por expulsión para instancias grandes.

La función considera:

- Disponibilidad docente.
- Choque docente.
- Choque sala.
- Choque estudiante.
- Sesiones distintas de una sección en días distintos.
- Presupuesto temporal.
- Presupuesto de retrocesos.

Aunque el código describe MRV y LCV, el nombre exacto de las heurísticas no coincide con una estructura formal independiente. Está implementado dentro de `build_greedy_baseline`.

NO ESPECIFICADO EN EL PROYECTO:

- Cota formal exacta.
- Demostración experimental que el cambio de reparación hizo más rápido al perfil medio.
- Garantía de que el presupuesto no impida encontrar factibilidad.

### 4.3 Movimientos vecinales

`FeasibleMoves`, `src/uctp_sa/moves.py`, implementa tres movimientos:

#### Mover

- Elige una sesión.
- Excluye días ya usados por otra sesión de la misma sección.
- Filtra disponibilidad docente.
- Filtra choques con docente, estudiante y sala.
- Elige una sala compatible y libre.
- Aplica tentativamente y llama `is_factible`.
- Deshace si no queda factible.

#### Intercambiar

- Elige dos sesiones.
- Intercambia día, bloque y sala.
- Aplica tentativamente.
- Ejecuta `is_factible`.
- Deshace si falla.

#### Reasignar sala

- Elige una sesión.
- Cambia solo sala.
- Exige capacidad suficiente y slot libre.
- Aplica tentativamente y valida factibilidad completa.

La selección usa:

- 55 % mover.
- 35 % intercambiar.
- 10 % reasignar sala.

Son parámetros de `CONFIGURACIONES` y de `OptimizationConfig`.

### 4.4 Validación completa

`is_factible` comprueba:

- Disponibilidad docente.
- Choques de docente.
- Choques de sala.
- Aforo.
- Choques de estudiante.
- Número de días distintos por sección.
- Completitud de sesiones.
- Correspondencia entre asignaciones y sesiones.

### 4.5 Simulated Annealing

El flujo principal está en `simulated_annealing_move`, `src/uctp_sa/sa.py`.

1. Copia asignaciones de la solución inicial.
2. Verifica que contenga todas las sesiones.
3. Calcula costo completo inicial.
4. Copia el mejor estado.
5. Inicializa RNG con la semilla SA.
6. Opcionalmente calibra T0.
7. Ajusta iteraciones por nivel.
8. Calcula alfa.
9. Genera movimientos factibles.
10. Aplica el movimiento.
11. Detecta conflictos duros.
12. Calcula delta incremental.
13. Aplica Metropolis.
14. Guarda el mejor estado factible.
15. Enfría al completar cada nivel.
16. Termina por iteración, tiempo o cancelación.

### 4.6 Temperatura

Implementado como:

```text
T_nuevo = T_actual × alfa
```

El modo histórico usa:

```text
alfa = (T_final / T0)^(1 / (niveles - 1))
```

Fuente: `calculate_alpha`, `src/uctp_sa/sa.py`.

### 4.7 Calibración antigua

`calibrate_initial_temperature`, `src/uctp_sa/sa.py`:

- Usa 500 propuestas por defecto.
- Busca deltas positivos.
- Calcula:

```text
T0 = promedio(ΔC positivos) / -ln(0.8)
```

Esta regla busca una aceptación inicial aproximada de 80 %.

### 4.8 Calibración por tasa nueva

`calibrate_initial_temperature_acceptance`, `src/uctp_sa/sa.py`:

- Usa un RNG propio derivado de la semilla.
- Muestrea propuestas factibles.
- Solo conserva deltas positivos.
- Usa bisección sobre T0.
- Busca:

```text
promedio(exp(-ΔC / T0)) ≈ tasa_objetivo
```

La tasa objetivo está limitada por el código a 20–30 %.

Los resultados reales registrados en `output/diagnostico/fase_b.json`:

- Perfil bajo: T0 4.872542, 277 deltas positivos.
- Perfil alto: T0 6.634206, 19 deltas positivos.

### 4.9 Presupuesto derivado

El proyecto añade ahora parámetros:

- `--k-per-session`.
- `--level-length-sessions`.
- `--acceptance-target`.
- `--allow-infeasible`.
- `--hard-conflict-weight`.

La fórmula derivada implementada es:

```text
N = k × sesiones
L = nivel_sesiones × sesiones
alfa = (Tf / T0)^(L / N)
```

Fuente: `calculate_derived_alpha`, `src/uctp_sa/sa.py`.

NO ESPECIFICADO EN EL PROYECTO:

- Que estos parámetros estén integrados en `_run_config_task` de los experimentos multisemilla.
- Resultado oficial generado con estas opciones.

### 4.10 Criterios de parada

La ejecución termina si:

- Se alcanza `max_iterations`.
- Expira `maximum_seconds`.
- Se cancela mediante archivo o señal.
- Se alcanza una excepción SA.

Los metadatos registran `stopped_by` y `time_capped`.

En `src/uctp_sa/experiment.py`, `_run_config_task` elimina `stopped_by` y `seconds_elapsed` antes de agregarlos al resumen, aunque conserva tiempo e iteraciones por segundo en el bloque `runtime`.

NO ESPECIFICADO EN EL PROYECTO:

- Tratamiento uniforme de `stopped_by` en todos los resúmenes.
- Alarma automática que impida publicar una corrida `time_capped` como oficial.

### 4.11 Modo temporalmente infeasible

En `--allow-infeasible`:

- El movimiento puede mantener conflictos duros temporalmente.
- El costo temporal agrega:

```text
C_temporal = V + wU + pE + 50 × H
```

- Se conserva la mejor solución solo si `candidate_hard == 0`.
- La solución devuelta no se construye deliberadamente como infactible.

El peso temporal por defecto es 50.

Por defecto `allow_infeasible=False`, así que el comportamiento continúa rechazando conflictos duros.

## 5. Fundamento matemático y modelo

### 5.1 Restricciones duras

El modelo exige:

- Cada sesión pertenece a una sección y a su docente.
- Cada sesión aparece una vez.
- Un estudiante no puede tener dos sesiones simultáneas.
- Un docente no puede dictar dos sesiones simultáneas.
- Una sala no puede recibir dos sesiones simultáneas.
- La sala debe tener capacidad suficiente.
- El docente debe estar disponible.
- Las sesiones de una sección deben estar en días distintos.
- Ninguna asignación debe referenciar sesiones, docentes o bloques inexistentes.

Esto está implementado en `verify_solution`, `src/uctp_sa/verifier.py`, y parcialmente en `is_factible`, `src/uctp_sa/moves.py`.

### 5.2 Ventana

Para un estudiante y día:

- Se toman los bloques ocupados.
- La ventana cuenta los bloques libres entre el mínimo y el máximo ocupados.

Ejemplo:

```text
Ocupación B1 y B4 → ventanas = B2 y B3 = 2
```

Fuente: `_windows`, `src/uctp_sa/sa.py`, y el cálculo independiente de `verify_solution`, `src/uctp_sa/verifier.py`.

### 5.3 U

`U` cuenta pares estudiante-día con exactamente una clase.

Fuente:

- `_daily_load_metrics`.
- `daily_overload_metrics`, `src/uctp_sa/moves.py`.
- `verify_solution`, `src/uctp_sa/verifier.py`.

### 5.4 E

Con tope diario igual a 4:

```text
E = Σ estudiante,día max(0, clases_del_día - 4)
```

Fuente: `daily_overload_metrics`, `src/uctp_sa/moves.py`, y `verify_solution`, `src/uctp_sa/verifier.py`.

### 5.5 Costo completo

```text
C = 10000 × H + V + 2 × U + 3 × E
```

Fuente: `_cost_details`, `src/uctp_sa/sa.py`.

Con el costo temporal opt-in:

```text
C_temp = V + 2U + 3E + peso_temporal × H
```

El peso temporal actual por defecto es 50.

### 5.6 Metropolis

Para ΔC:

- Si ΔC ≤ 0, aceptar.
- Si ΔC > 0, aceptar con probabilidad `exp(-ΔC/T)`.

Fuente: bucle principal de `simulated_annealing_move`.

### 5.7 Incremental

`incremental_window_cost`:

- Identifica estudiantes afectados.
- Identifica días afectados.
- Recalcula ventanas y U antes y después en ese subconjunto.
- Reconstruye totales globales de ventanas y U.
- Recalcula E usando las asignaciones completas disponibles.

Una prueba comparó 5000 movimientos aleatorios factibles en perfiles bajo y medio. En esos movimientos coinciden exactamente:

- C.
- V.
- U.
- E.

Fuente: `test_incremental_cost_components_match_full_after_5000_moves_in_low_and_medium`, `tests/test_sa.py`, y `output/diagnostico/FASE_A.md`.

NO ESPECIFICADO EN EL PROYECTO:

- Prueba formal de equivalencia incremental para todas las clases de movimiento posibles.
- Demostración matemática de que el cálculo incremental y completo son idénticos para cualquier grilla configurable.
- Garantía formal de que no exista deriva.

### 5.8 Auditoría

Con `audit_every=N`, el motor:

1. Recalcula `_cost_details`.
2. Compara con el costo acumulado.
3. Lanza `SAError` si la diferencia supera `1e-9`.

Fuente: `simulated_annealing_move`, `src/uctp_sa/sa.py`.

## 6. Experimentos y estadística

### 6.1 Experimento bajo oficial

En `output/experiments/low-36k-a-d-20261216-010212/`:

- 10 semillas.
- 36.000 iteraciones.
- Configuración `a_original`.
- Configuración `d_calibrated_l10`.

Resultados:

- `a`: promedio 36.36 %, mínimo 26.84 %, máximo 49.67 %.
- `d`: promedio 36.70 %, mínimo 27.13 %, máximo 51.70 %.
- Todas las soluciones tuvieron cero conflictos duros.

Wilcoxon:

- Línea base contra mejor configuración: p=0.001953125.
- `a` contra `d`: p=0.845703125.

Este es el único resultado multisemilla completo verificable en los JSON disponibles.

### 6.2 Perfil alto

Hay una ejecución alta completa de una semilla:

- Base: 3115 ventanas.
- `a/b/d`: 2960 ventanas, reducción 4.9759 %.
- `c`: 2991 ventanas, reducción 3.9807 %.

Hay una ejecución de cinco semillas que quedó incompleta o fallida:

- `experiment_metadata.json` declara `status="failed"`.
- Solo aparecen tres valores base completos: 3115, 2921 y 3071.

NO ESPECIFICADO cuál tarea falló ni debe considerarse el resumen como oficial.

### 6.3 Movilidad observada

Cálculos almacenados en `output/diagnostico/fase_b.json`:

Perfil bajo:

- Sesiones: 60.
- Destinos mínimos: 1.
- Mediana: 2.
- Máximo: 6.
- Sesiones con 0–1 destinos: 35 %.
- Intercambios factibles muestreados: 6.34 %.

Perfil alto:

- Sesiones: 240.
- Destinos mínimos: 1.
- Mediana: 1.
- Máximo: 2.
- Sesiones con 0–1 destinos: 91.25 %.
- Intercambios factibles muestreados: 3.32 %.

La velocidad observada en perfil alto:

- Antes de máscaras persistentes: aproximadamente 28.92 iter/s.
- Después de máscaras: 48.68 iter/s.

La prueba de determinismo 1 vs 3 workers produjo, en 500 iteraciones:

- `a`: 3078 ventanas.
- `b`: 3088 ventanas.
- `d`: 3088 ventanas.

Tanto con 1 como con 3 workers.

## 7. Diferencias documentación vs. implementación

### Coincidencias reales

- Pydantic v1.0 coincide con `contracts/models.py`.
- Hash SHA-256 coincide con `contracts/io.py`.
- Backend y frontend están implementados.
- Express usa el CLI Python como proceso externo.
- La CLI incluye SA, línea base, verificación y experimentos.
- El verificador no importa SA ni movimientos.
- Los pesos C=10000, 2 y 3 coinciden en código.
- La tolerancia diaria es 4.

### Discrepancias importantes

#### Suite de pruebas

- La documentación contiene cantidades antiguas como 68 o 43.
- La suite ejecutada durante el trabajo actual reportó 76 pruebas aprobadas.

NO ESPECIFICADO EN EL PROYECTO:

- Un documento único que conserve automáticamente la cantidad actual de pruebas.

#### Backend y frontend

- `README.md` dice que Express y Angular están fuera de alcance.
- El código actual sí implementa ambos.

Esto está desactualizado respecto de `backend/src/server.ts`, `backend/src/experiments.ts` y `frontend/src/app/`.

#### Informe final

- `INFORME_AVANCE_FINAL.md` contenía estados pendientes para perfil alto, backend y frontend aunque ya existían implementaciones o ejecuciones reales.
- Fue actualizado parcialmente, pero todavía debe revisarse contra el estado exacto del repositorio.

#### Guía de defensa

- Contiene secciones antiguas de máscaras de estudiante/día.
- Ahora se agregó una sección de máscaras persistentes por estudiante, docente y sala.
- Puede contener duplicación documental.

Fuente: `docs/GUIA_DEFENSA.md`, encabezado `5.4`.

NO ESPECIFICADO EN EL PROYECTO:

- Una auditoría automática que impida que documentos históricos contradigan el código.

#### Experimento alto

- Algunas tablas documentales describen el perfil alto como resultado completo.
- El JSON de cinco semillas declara `status="failed"`.
- Algunas semillas no tienen filas completas verificables.

Por tanto, el perfil alto no debe presentarse como experimento científico completo de cinco semillas.

#### `stopped_by`

- El SA crea `stopped_by` en su metadato.
- `_run_config_task` elimina ese campo antes de escribir la solución agregada.
- `runtime.stopped_by` puede quedar como `null`.

Fuente:

- `src/uctp_sa/sa.py`.
- `_run_config_task`, `src/uctp_sa/experiment.py`.

NO ESPECIFICADO EN EL PROYECTO:

- Estándar único para declarar `time_limit`, `iteration_limit`, cancelación y fallo en todos los JSON.

#### Configuración de T0 histórico

- El resumen antiguo habla de T0 46.235 como si fuera una calibración estable.
- La nueva calibración por 25 % da T0 4.872542 y 6.634206.

Ambos modos existen, pero no son equivalentes.

#### Parámetros derivados y modo infeasible

- Sí están implementados en `simulated_annealing_move` y CLI.
- No están integrados en `_run_config_task` del orquestador de experimentos.

NO ESPECIFICADO EN EL PROYECTO:

- Exposición de estas opciones desde `uctp-sa experiment`.
- Resultado oficial generado con estas opciones.

#### Verificador

Hay casos borde no cubiertos claramente:

- Una asignación con sala inexistente se registra en `issues`, pero no incrementa un contador específico `unknown_rooms`.
- Una asignación con día o bloque fuera de la grilla se registra en `issues`, pero no incrementa el contador hard correspondiente.

NO ESPECIFICADO EN EL PROYECTO:

- Categoría `unknown_rooms`.
- Categoría `invalid_grid_slot`.
- Prueba específica para ambos casos.

## 8. Preguntas exigentes de defensa técnica

### Arquitectura

1. ¿Por qué Pydantic y el verificador independiente hacen funciones distintas?

Pydantic valida forma y tipos; el verificador valida reglas de horario.

2. ¿Por qué el SA no escribe directamente en una base de datos?

La persistencia implementada usa JSON y archivos, no SQL. La trazabilidad y portabilidad son los mecanismos observables; `NO ESPECIFICADO EN EL PROYECTO` un estudio comparativo de rendimiento SQL vs JSON.

3. ¿Qué garantiza SHA-256?

Garantiza identidad del contenido canónico declarado por la instancia. No garantiza que la solución sea factible ni óptima.

### Línea base

4. ¿La línea base optimiza ventanas?

No. Construye una solución factible con heurísticas MRV/LCV y reparación, según `baseline.py`.

5. ¿Por qué puede ser exponencial?

Backtracking puede explorar un árbol de combinaciones. El límite temporal y el presupuesto limitan ejecución, pero no eliminan esa naturaleza.

### SA

6. ¿Qué hace exactamente el SA?

Explora vecindad factible, acepta mejoras y puede aceptar empeoramientos por Metropolis.

7. ¿Qué significa temperatura?

Controla la probabilidad de aceptar ΔC>0.

8. ¿Cómo se calcula alfa?

Histórico:

```text
(T_final/T0)^(1/(niveles-1))
```

Derivado:

```text
(T_final/T0)^(L/N)
```

9. ¿Qué pasa si el tiempo vence?

El código guarda la mejor solución encontrada y registra time-cap de acuerdo con el bucle. `_run_config_task` no preserva uniformemente `stopped_by`.

10. ¿Por qué `H` vale 10000?

No existe una calibración documentada. Es una prioridad dominante de factibilidad implementada directamente.

### Incremental

11. ¿El costo incremental cambió el motor?

Sí. Ahora decide con `incremental_window_cost` y usa `_cost_details` para auditoría; pruebas comprobaron C, V, U y E exactos en 5000 movimientos bajo y medio.

12. ¿Por qué no garantiza equivalencia universal?

La equivalencia fue probada por movimientos muestreados. `NO ESPECIFICADO EN EL PROYECTO` una prueba exhaustiva formal.

### Vecindad

13. ¿Por qué el perfil alto es más difícil?

El análisis real mostró mediana de un destino por sesión y 91.25 % con cero o un destino factible desde la línea base.

14. ¿Por qué la movilidad es baja?

Muchas sesiones comparten docente, estudiante, sala o días dentro de una sección. El dato proviene de una medición estática; `NO ESPECIFICADO EN EL PROYECTO` una fórmula teórica universal.

15. ¿El modo infeasible debe usarse por defecto?

No está activado por defecto. Solo se implementó como opción opt-in.

### Estadística

16. ¿Por qué diez semillas?

Permiten Wilcoxon pareado y estimar variación. `NO ESPECIFICADO EN EL PROYECTO` un tamaño muestral científico basado en cálculo de potencia previo.

17. ¿Qué demuestra p=0.001953125?

Evidencia fuerte de dirección sistemática en las diez semillas bajas frente a la hipótesis nula. No demuestra optimalidad ni validez real.

18. ¿Qué significa p=0.845703125?

No hay diferencia estadística detectable entre `a` y `d` en ese experimento. No prueba equivalencia.

### Alcance real

19. ¿Qué falla actualmente?

Perfil alto no tiene réplica suficiente, backend y frontend no están listados correctamente en documentación antigua, existe ambigüedad en metadatos de tiempo y el verificador tiene casos borde sin categoría específica.

20. ¿Qué haría después?

Ejecutar más semillas altas, activar auditoría, conservar `time_capped`, publicar solo resultados con H=0 y verificar explícitamente casos borde del verificador.

## Conclusión técnica

`uctp-sa` es un sistema híbrido de archivos, Python, Express y Angular que implementa:

- Generación sintética.
- Validación manual y Pydantic.
- Verificación independiente.
- Línea base MRV/LCV con backtracking.
- SA con vecindad factible.
- Costo incremental con auditoría.
- Máscaras persistentes.
- Calibración histórica y por tasa.
- Modo infeasible opt-in.
- Experimentos paralelos.
- Persistencia JSON y trazabilidad SHA-256.

Su fortaleza principal es la separación entre motor, línea base y verificador. Su debilidad principal no está documentada como fallo teórico único: la vecindad efectiva es estrecha en perfil alto y el proyecto aún no demuestra resultados multisemilla sólidos ni tiene una integración uniforme de todas las nuevas opciones experimentales.
