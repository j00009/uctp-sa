# Guía de estudio y defensa — UCTP-SA

> Alcance de esta guía: explica únicamente lo que puede sustentarse en el código y en los JSON reales. Cuando una afirmación no fue confirmada se marca **NO VERIFICADO**; cuando no existe se marca **NO IMPLEMENTADO**.

## Índice

1. [Cómo usar esta guía](#1-cómo-usar-esta-guía)
2. [Modelo del problema UCTP](#2-modelo-del-problema-uctp)
3. [Recorrido punta a punta](#3-recorrido-punta-a-punta)
4. [Ingeniería de datos y trazabilidad](#4-ingeniería-de-datos-y-trazabilidad)
5. [Estructuras de datos reales](#5-estructuras-de-datos-reales)
6. [Algoritmos](#6-algoritmos)
7. [Estadística](#7-estadística)
8. [Resultados oficiales reales](#8-resultados-oficiales-reales)
9. [Decisiones de diseño y alternativas](#9-decisiones-de-diseño-y-alternativas)
10. [Preguntas de defensa](#10-preguntas-de-defensa)
11. [Material rápido](#11-material-rápido)

# 1. Cómo usar esta guía

La defensa oral debe separar cuatro ideas: **qué problema se resuelve**, **cómo se implementó**, **qué demostraron los resultados** y **qué no demostraron**. Para cada concepto se usa esta secuencia:

1. Qué es, en una o dos frases.
2. Ejemplo mínimo con números.
3. Dónde está en el código.
4. Por qué se eligió y qué alternativa existía.
5. Pregunta típica del jurado y respuesta modelo.

## Diagrama general

```mermaid
flowchart LR
    CLI[CLI uctp-sa] --> G[Generador sintético]
    G --> I[instance.json]
    G --> W[reference_solution.json]
    I --> B[Línea base]
    B --> BS[baseline_solution.json]
    I --> V[Verificador]
    BS --> V
    W --> V
    I --> SA[Simulated Annealing]
    BS --> SA
    SA --> SS[solution.json]
    SS --> V
    V --> R[report.json]
    BS --> C[Comparador]
    R --> C
    C --> O[comparison.json]
    O --> API[API Express]
    API --> UI[Angular]
```

---

# 2. Modelo del problema UCTP

## 2.1 UCTP

**Qué es:** UCTP significa *University Course Timetabling Problem*. Es el problema de asignar sesiones de cursos a días, bloques horarios y salas, respetando conflictos de personas y recursos.

**Ejemplo mínimo:** hay tres estudiantes, cada uno inscrito en dos secciones. Si A1 se asigna a Lunes–B1 y A2 también a Lunes–B1, ambos comparten espacio y tiempo cuando comparten estudiante. El sistema debe mover una sesión.

**Dónde está:** `src/uctp_sa/domain.py`, dataclass `Assignment`, y `src/uctp_sa/generator.py`, función `generate_instance`. Las entidades están en `Grid`, `Student`, `Teacher`, `Room`, `Section`, `Session`, `Enrollment` y `Assignment`.

**Elección y alternativa:** se modeló como documentos JSON y objetos Python. Una alternativa sería una base de datos relacional o un solver de optimización; se prefiere un modelo simple, reproducible y auditable para el prototipo.

**Pregunta típica:** ¿Qué significa asignar una sesión? Significa completar una fila con `session_id`, `section_id`, docente, día, bloque y sala.

## 2.2 Restricciones duras

**Qué es:** una restricción dura es obligatoria. Si se rompe, la solución no es válida. Aquí incluye choque de estudiante, choque de docente, choque de sala, aforo insuficiente, disponibilidad docente, identidad y días distintos de las sesiones de una sección.

**Ejemplo mínimo:** si dos sesiones del estudiante E1 quedan a Martes–B2, el verificador suma un conflicto de estudiante. Si una sala tiene capacidad 20 y la sección tiene 25 estudiantes, también suma otro conflicto.

**Dónde está:** `verify_solution`, en `src/uctp_sa/verifier.py`, y `is_factible`, en `src/uctp_sa/moves.py`. Los conflictos se cuentan con conjuntos de claves como `(estudiante, día, bloque)`.

**Elección y alternativa:** se exige factibilidad desde la vecindad y además se verifica desde cero. La alternativa sería permitir horarios inválidos y penalizarlos; el proyecto usa ambas defensas, con peso duro 10000 para impedir que una restricción blanda gane.

**Pregunta típica:** ¿Por qué el sistema verifica dos veces? Porque el motor necesita ser rápido y el verificador debe ser independiente; una coincidencia entre ambos no puede aceptar una solución sin comprobar por separado.

## 2.3 Ventanas y Días con una clase

**Qué es:** una ventana es un bloque libre situado entre la primera y la última clase de un estudiante en un día. El programa busca minimizar ventanas. `U` cuenta los estudiante–día con exactamente una clase.

**Ejemplo mínimo:** si E1 tiene clases en B1 y B4 el día lunes, B2 y B3 están libres; existen dos ventanas. Si tiene una sola clase y ninguna entre extremos, cuenta una unidad en `U`.

**Dónde está:** `_windows`, en `src/uctp_sa/sa.py`, y el cálculo independiente de ventanas en `verify_solution`, en `src/uctp_sa/verifier.py`.

**Elección y alternativa:** se usa la dispersión dentro del día como una señal comprensible para los estudiantes. La alternativa sería una media diaria o un orden lexicográfico, pero no expresa directamente tiempo perdido.

**Pregunta típica:** ¿Una ventana es una hora libre? Es un bloque libre dentro del intervalo que va desde la primera hasta la última clase del estudiante ese día. Los bloques antes de la primera o después de la última no se cuentan.

## 2.4 Sobrecarga diaria E

**Qué es:** `E` suma cuánto excede la carga diaria por estudiante al tope configurable, que actualmente es 4. Por ejemplo, cinco clases producen exceso 1 y seis producen exceso 2.

**Ejemplo mínimo:** en Jueves, E1 tiene B1, B2, B3, B4 y B5. Tiene cinco bloques ocupados; si el tope es 4, `E=1`. Si otro estudiante tiene seis clases, aporta `2`.

**Dónde está:** `daily_overload_metrics`, en `src/uctp_sa/moves.py`, y el cálculo independiente dentro de `verify_solution`, en `src/uctp_sa/verifier.py`. El costo se combina en `_cost_details`, `src/uctp_sa/sa.py`.

**Elección y alternativa:** `E` previene que el SA concentre demasiadas clases en un día al buscar pocas ventanas. Alternativas son limitar un máximo fijo sin costo gradual o reorganizar por día con un vértice duro.

**Pregunta típica:** ¿Por qué no basta con ventanas? Porque un horario puede tener pocas ventanas concentrando cinco o seis clases en un mismo día.

## 2.5 Función de costo

**Qué es:** el costo es `C = 10000·H + V + w·U + p·E`, con `w=2`, `p=3` y tope diario `4` según `optimization_config`.

**Ejemplo mínimo:** una solución tiene `H=0`, `V=10`, `U=3` y `E=2`. Su costo es `0 + 10 + 2·3 + 3·2 = 22`. Si hubiera un conflicto duro, `H=1` agrega 10000 y domina el resultado.

**Dónde está:** `_cost_details`, en `src/uctp_sa/sa.py`, con pesos en `src/uctp_sa/config.py` y medición independiente en `src/uctp_sa/verifier.py`.

**Elección y alternativa:** el peso 10000 separa claramente factibilidad y calidad. Alternativas serían excluir cualquier solución infactible desde el principio, usar orden lexicográfico `(H, V, U, E)` o usar pesos calibrados con datos reales. **El proyecto no demuestra que 10000, 2 y 3 sean óptimos**; son decisiones configurables y justificadas por separación de objetivos.

**Pregunta típica:** ¿Por qué esos pesos? Las restricciones duras no pueden negociarse, así que reciben penalización dominante. `w=2` pondera doble presencia de un día con una sola clase y `p=3` penaliza la sobrecarga diaria; no hay prueba empírica de optimalidad de los parámetros.

## 2.6 Por qué es difícil y qué es una heurística

**Qué es:** la dificultad viene de asignar sesiones a días, bloques y salas combinando restricciones. Una heurística es una regla práctica que busca buenas soluciones, sin prometer óptimo global. El SA es una heurística probabilista.

**Ejemplo mínimo:** con 60 sesiones y 30 posibles destinos, el número de asignaciones no es exactamente 30 elevado a 60 por los conflictos, pero ese es el tipo de explosión combinatoria que hace imposible intentar todas las combinaciones.

**Dónde está:** generación en `src/uctp_sa/generator.py`; vecindad y SA en `src/uctp_sa/moves.py` y `src/uctp_sa/sa.py`.

**Elección y alternativa:** se usó SA porque permite explorar escenarios peores de forma controlada. Una alternativa exacta podría enumerar y resolver por programación entera, pero no está implementada ni dimensionada para estos perfiles.

**Pregunta típica:** ¿La explosión combinatoria demuestra que no existe solución? No. Solo muestra que una búsqueda exhaustiva es costosa. Hay soluciones factibles, pero encontrar el mínimo exacto puede ser impráctico.

# 3. Recorrido punta a punta

## 3.1 Inicio del experimento

Cuando ejecuto `uctp-sa experiment --profile low --seeds 10 --iterations 36000 --init baseline --configs a,d --name ejemplo`, el punto de entrada se encuentra en `build_parser` y `_run`, dentro de `src/uctp_sa/cli.py`. `_run` valida y llama a `run_experiment`.

**Qué ocurre:**

1. `run_experiment` crea una carpeta de ejecución con el nombre generado por `generate_experiment_name`. Ejemplo real: `low-36k-a-d-20261216-010212`.
2. Escribe `experiment_metadata.json` usando escritura atómica.
3. `_run_experiment_impl` interpreta perfil, semillas, iteraciones, inicialización y configuraciones.
4. Crea `low/` y después `seed-2027/`, `seed-2031/`, etc.

**Ejemplo mínimo:** el perfil bajo usa 30 secciones, 300 estudiantes, 15 docentes y 10 salas, según `config_from_profile` en `src/uctp_sa/config.py`.

**Pregunta típica:** ¿Cómo sabe el programa qué semillas usar? `DEFAULT_SEEDS` contiene las diez semillas oficiales; `--seeds 10` toma las diez primeras. El código permite una cantidad menor o la lista completa si se solicita más.

## 3.2 Preparación de cada semilla

`_prepare_seed_task` crea la instancia y la testigo. `generate_instance`, en `src/uctp_sa/generator.py`, usa `Random(cfg.seed)` y produce JSON con entidades e inscripciones. La testigo se guarda como `reference_witness.json` dentro de la carpeta de experimento.

Después se construye la línea base con `build_greedy_baseline`, en `src/uctp_sa/baseline.py`. Se verifica con `verify_solution`, en `src/uctp_sa/verifier.py`, y se escriben:

- `instance.json`
- `reference_witness.json`
- `baseline_solution.json`
- `baseline_report.json`

**Por qué:** separa datos, solución testigo, línea base y verificación. **Alternativa:** inicializar únicamente desde una solución testigo o generar SA sin solución inicial. **NO se implementó** una elección aleatoria inicial independiente en el experimento oficial.

## 3.3 Ejecución de configuraciones SA

`_run_config_task` lee la instancia y la línea base, elige `baseline` o `witness` según `--init`, y llama a `simulated_annealing_move`.

Las configuraciones reales son:

- `a_original`: T0=100, sin calibración, L=200 iteraciones por nivel.
- `b_calibrated`: califica T0 con 500 muestras.
- `c_calibrated_l`: T0 calibrada y `L=50 × sesiones`.
- `d_calibrated_l10`: T0 calibrada y `L=10 × sesiones`.

Cada tarea escribe `solution.json` y `report.json` dentro de `seed-X/configuracion/`. Luego `_summarize` agrega ventanas y estadísticas en `seed_summary.json` y `experiment_summary.json`.

## 3.4 Comparación, API y web

`_summarize` calcula reducción porcentual:

`(ventanas_base - ventanas_SA) / ventanas_base × 100`.

También llama a SciPy para Wilcoxon. El backend Express expone:

- `GET /api/v1/experiments`: lista experimentos.
- `GET /api/v1/experiments/summary?path=...`: devuelve el resumen.
- `GET /api/v1/experiments/compare?path=...`: devuelve líneas base y SA por semilla.

Las rutas están en `backend/src/experiments.ts`. Angular carga esos endpoints con `HttpClient` en `ExperimentsPageComponent`, `frontend/src/app/features/experiments/experiments-page.component.ts`. Selecciona automáticamente el primer experimento con al menos diez semillas, 36000 iteraciones y completo.

**Pregunta típica:** ¿Qué confirma la web? Que el backend puede leer los JSON existentes y presentarlos. No vuelve a ejecutar el SA ni recalcula el experimento en el navegador.

# 4. Ingeniería de datos y trazabilidad

## 4.1 Pipeline basado en archivos

**Qué es:** los módulos intercambian documentos JSON persistidos en carpetas. Esta arquitectura evita acoplar Python con Express o Angular.

**Ejemplo mínimo:** `instance.json` alimenta baseline, SA y verificador. Si el hash cambia, una solución ya no coincide con esa instancia.

**Dónde está:** archivos de entrada/salida en `src/uctp_sa/cli.py`, `src/uctp_sa/experiment.py` y API en `backend/src/experiments.ts`.

**Elección y alternativa:** archivos son simples y auditablemente recuperables. Una base de datos permitiría consultas y concurrencia más avanzadas, pero agregaría instalación y esquema operativo.

**Pregunta típica:** ¿Qué pasa si dos procesos escriben a la vez? Cada destino tiene una ruta distinta o escritura atómica. No hay transacción distribuida ni bloqueo global: **NO IMPLEMENTADO**.

## 4.2 Pydantic y contratos

**Qué es:** Pydantic valida tipos y campos. Los modelos están en `src/uctp_sa/contracts/models.py`; verifican, por ejemplo, que `capacity` sea entero y que una solución tenga SHA-256 de 64 caracteres.

**Ejemplo mínimo:** una solución sin `instance_sha256` puede marcarse como migrable si la versión es antigua, pero una solución v1.0 con hash inválido falla el patrón requerido.

**Dónde está:** `ContractModel`, `Instancia`, `Solucion`, `ReporteVerificador`, `Comparacion` y otros modelos en `models.py`; validación desde CLI en `cli.py`.

**Elección y alternativa:** Pydantic ofrece validación y generación de esquema. La alternativa sería validación manual; el proyecto mantiene la rama manual en `domain.py` y `parse_instance`, además de Pydantic para contratos.

**Pregunta típica:** ¿Pydantic reemplaza al verificador? No. Pydantic valida forma y tipos; el verificador valida reglas de horario y conflictos.

## 4.3 JSON Schema y migración

**Qué es:** JSON Schema describe estructuralmente los documentos. El exportador crea archivos en `schemas/`; `migrate_document`, en `src/uctp_sa/contracts/migration.py`, convierte 0.1 a 1.0.

**Ejemplo mínimo:** una instancia sin `schema_version` recibe 1.0 al migrar. Una solución 0.1 recibe `solution_version=1.0` y campos de identidad por defecto.

**Dónde está:** `migrate_document` y `uctp-sa schema export`, en `src/uctp_sa/cli.py`.

**Elección y alternativa:** migración explícita evita leer formatos incompatibles sin aviso. Alternativa sería rechazar versiones antiguas. El proyecto acepta migración, pero fija límites por tipo de documento.

**Pregunta típica:** ¿Puede una solución vieja tener hash falso? La migración coloca 64 ceros como valor provisional si falta identidad. El CLI puede rechazar identidad incompatible antes de verificar.

## 4.4 Hash SHA-256

**Qué es:** el hash identifica la instancia convirtiendo el JSON a una representación canónica: claves ordenadas, sin espacios y Unicode intacto.

**Ejemplo mínimo:** cambiar `EST0001` por `EST9999` cambia el contenido y produce otro hash. Reordenar las claves del mismo objeto no debería cambiarlo.

**Dónde está:** `canonical_json_hash`, en `src/uctp_sa/contracts/io.py`. `add_solution_identity` añade `instance_id` e `instance_sha256`; `validate_solution_identity` detecta coincidencia.

**Elección y alternativa:** SHA-256 permite comparar integridad de forma compacta. Una alternativa sería comparar todo el objeto o guardar `instance_id` solamente; el proyecto usa ambos identificadores.

**Pregunta típica:** ¿Garantiza que la solución sea correcta? No. Garantiza que el archivo declara la instancia de entrada exacta que fue usada. La corrección dura depende del verificador.

## 4.5 Escritura atómica

**Qué es:** `atomic_write_json` crea un archivo temporal en el mismo directorio, escribe, llama a `fsync` y ejecuta `os.replace` al destino.

**Ejemplo mínimo:** si se produce un error al escribir, el temporal se elimina y `destino.json` sigue siendo el último archivo completo. No se debe leer un archivo medio escrito.

**Dónde está:** `atomic_write_json`, `src/uctp_sa/contracts/io.py`.

**Elección y alternativa:** escribir directamente puede cortar el JSON ante una falla. La alternativa sería una base de datos con transacciones o renombrado posix en Windows; aquí se usa renombrado equivalente disponible en Python.

**Pregunta típica:** ¿Es una escritura atómica de todo el sistema? No. Es una sustitución atómica de un archivo individual dentro de su sistema de archivos. No constituye una transacción global entre varios JSON.

## 4.6 Determinismo y reproducibilidad

**Qué es:** reproducibilidad significa obtener resultados equivalentes cuando se repiten los parámetros y semillas. `Random(seed)` controla los azarosos. Las listas se ordenan antes de algunas recorridas; `sorted(instance["sessions"])` y `sorted(assignments)` reducen ambigüedades.

**Ejemplo mínimo:** la semilla 2027 genera siempre el mismo perfil sintético y en el SA usa `Random(2027)`.

**Dónde está:** `random.Random` en generador, línea base y SA; `_prepare_seed_task` y `_run_config_task` en `experiment.py`; test `test_subprocess_reproducibility_across_hash_seeds`.

**Elección y alternativa:** reproducibilidad permite auditoría. Una alternativa sería no fijar semillas y solo reportar distribución; el proyecto fija semillas oficiales.

**Por PYTHONHASHSEED:** el test ejecuta el CLI con `PYTHONHASHSEED=0` y `12345` y compara instancia, línea base y solución, ignorando tiempo, identidad de proceso y SHA; los otros JSON en el test siguen comparándose. Esto confirma que al menos este flujo pequeño no depende del hash del proceso. **NO se verificó con el experimento oficial completo desde cero** y no hay un bloque automático que establezca `PYTHONHASHSEED` dentro del programa.

**Bloque runtime:** en `experiment.py` existe un objeto `runtime` dentro de `seed_summary.json` con segundos, iteraciones por segundo, PID fijo como `null` y estado. El SA guarda metadatos en `sa_metadata`, pero `_run_config_task` elimina su `seconds_elapsed` y `stopped_by` antes de agregar el bloque. Esto permite registrar duración sin mezclar metadatos internos. **NO hay** un bloque único estandarizado en todos los JSON de solución.

**Pregunta típica:** ¿Determinismo garantiza igual tiempo de ejecución? No. Garantiza más bien igual trayectoria lógica ante igual semilla; el tiempo depende del hardware y carga del sistema.

## 4.7 Separación solución testigo, línea base y SA

**Qué es:** la testigo viene del generador y representa una solución conocida. La línea base es construida independientemente por el algoritmo voraz. El SA inicia desde una solución elegida y produce otra solución.

**Ejemplo mínimo:** para semilla 2027, la línea base tenía 722 ventanas. La solución `a_original` tuvo 409 y `d` tuvo 426.

**Dónde está:** `generate_instance` en `generator.py`, `build_greedy_baseline` en `baseline.py`, `simulated_annealing_move` en `sa.py`.

**Elección y alternativa:** separar permite saber qué mejora realmente el SA. La alternativa sería medir SA contra sí mismo desde una solución cualquiera; esa medición sería menos defendible.

**Pregunta típica:** ¿La testigo participa en la línea base oficial? En la ejecución oficial documentada, `_run_config_task` selecciona `init=baseline`; el parámetro inicialización no aparece en los resultados agregados de forma más rica, así que **NO VERIFICADO** desde el `experiment_summary` si hubo metadato específico, aunque el inventario usa como probable baseline. El flujo de código sí ofrece `baseline` y `witness`.

## 4.8 Verificador independiente

**Qué es:** el verificador lee instancia y solución y recomputa desde cero restricciones, ventanas y carga. No llama a `_cost`, `_windows` ni a `moves`.

**Ejemplo mínimo:** si SA dice cero conflictos y 409 ventanas, el verificador debe devolver 409 ventanas y cero conflictos. En el experimento 2027, ambos coincidieron.

**Dónde está:** `src/uctp_sa/verifier.py`, función `verify_solution`.

**Elección y alternativa:** independizar evita que un error del motor acepte su propio cálculo. La alternativa sería confiar en contadores internos; el proyecto rechaza eso.

**Pregunta típica:** ¿Comparten código? El verificador importa Pydantic, dominio y configuración, pero no importa el módulo SA ni `moves`; sí existen cálculos paralelos de ventanas y carga. No es una verificación formalmente externa a Python, pero sí independiente a nivel de implementación.

## 4.9 Carpetas de salida

**Qué es:** cada ejecución recibe una carpeta raíz con perfil, semilla y configuración. Esto permite preservar resultados históricos.

**Ejemplo mínimo:** `output/experiments/low-36k-a-d-20261216-010212/low/seed-2027/a_original/solution.json`.

**Dónde está:** `run_experiment`, `run_root`, `profile_root` y `config_dir`, en `src/uctp_sa/experiment.py`.

**Elección y alternativa:** la jerarquía conserva trazabilidad. Alternativa sería una base de datos o un único JSON agregado. El proyecto usa ambos: archivos detallados y resúmenes agregados.

**Pregunta típica:** ¿Puede un nombre chocar con otro experimento? `run_experiment` verifica existencia y agrega `-001`, `-002`, etc.

# 5. Estructuras de datos reales

## 5.1 Diccionarios

**Qué es:** un diccionario guarda pares clave–valor para acceso por identificador. Aquí asignaciones se indexan por `session_id` y secciones por `section_id`.

**Ejemplo mínimo:** `assignments["SES-001"] = {day: "LUNES", block_id: "B1", room_id: "R1"}`.

**Dónde está:** `simulated_annealing_move`, `build_greedy_baseline` y `verify_solution`.

**Costo:** consulta, inserción y borrado promedio O(1). Iterar todos los elementos es O(n). **NO se garantiza O(1) en presencia de colisiones adversas**, pero Python usa una implementación optimizada.

**Elección y alternativa:** una lista exigiría buscar una sesión desde el comienzo, O(n). El diccionario es adecuado para identificadores únicos.

**Pregunta típica:** ¿Por qué no una tabla? Porque el código se ejecuta en memoria; una tabla SQL sería más lenta y no simplificaría el algoritmo principal.

## 5.2 Conjuntos

**Qué es:** un conjunto representa pertenencia sin elementos repetidos. Se usa para docente ocupado, sala ocupada, estudiante ocupado y disponibilidad.

**Ejemplo mínimo:** `teacher_busy={("DOC1","LUNES","B1")}`. Si la clave ya existe, el docente está ocupado.

**Dónde está:** `build_greedy_baseline`, `FeasibleMoves` y `verify_solution`.

**Costo:** agregar, eliminar y consultar promedio O(1); iterar O(n).

**Elección y alternativa:** una lista podría comprobar presencia con O(n). El conjunto reduce el costo y hace explícita la ausencia de duplicados.

**Pregunta típica:** ¿Los conjuntos pueden perder una clave por repetición? Sí si contienen elementos repetidos —pero ese es precisamente el requisito: una clave no necesita aparecer varias veces.

## 5.3 Listas

**Qué es:** una lista mantiene una secuencia ordenada o colecciones de candidatos. Se usa para estudiantes, sesiones, destinos y curvas de temperatura.

**Ejemplo mínimo:** `destinations=[("LUNES","B1","R1"),("MARTES","B2","R2")]`.

**Dónde está:** `_windows`, `build_greedy_baseline`, `curve` y `proposal`.

**Costo:** acceder por índice O(1), insertar al final promedio O(1), insertar al inicio O(n), buscar linealmente O(n).

**Elección y alternativa:** una lista es natural para recorrer días y bloques. Para pertenencia masiva se combina con conjuntos.

**Pregunta típica:** ¿Podría ser mejor una cola? Una cola serviría para reparación por cola, pero no reemplaza la lista de candidatos; `repair_partial` usa una cola lógica implementada como `list`.

## 5.4 Máscaras de bits por estudiante y día

**Qué es:** una máscara representa qué bloques ocupó un estudiante usando un bit por bloque. `_slot_masks` construye `student_masks[estudiante][día]`.

**Ejemplo mínimo:** con seis bloques, ocupar B1 y B4 produce `001001` en representación binaria si se usa bit cero para B1. El operador `|` agrega ocupación sin lista adicional.

**Dónde está:** `_slot_masks`, `src/uctp_sa/moves.py`.

**Costo:** construir las máscaras recorre asignaciones y estudiantes: depende del total de estudiantes afectados y clases, aproximadamente O(asignaciones × estudiantes por sección). Consultar o combinar una máscara puede ser O(1) para pocos bits, aunque Python usa enteros; no existe bit indexado de forma vectorial externa.

**Elección y alternativa:** mejora la representación compacta frente a conjuntos de bloques. La alternativa más simple es recalcular listas; el código conserva máscaras aunque el cálculo actual de ventanas vuelve a usar conjuntos y listas.

**Pregunta típica:** ¿El programa usa realmente máscaras en el costo? `_slot_masks` las construye en reasignación de sala, pero el costo incremental usa conjuntos ocupados y `_windows`. Por ello no declarar que son el núcleo de toda la optimización.

## 5.4 Máscaras de bits por estudiante, docente y sala

**Qué es:** una máscara representa qué slots están ocupados usando un bit por día y bloque. Ahora `FeasibleMoves` mantiene enteros persistentes `student_masks`, `teacher_masks` y `room_masks`.

**Ejemplo mínimo:** con seis bloques, ocupar B1 y B4 produce una máscara donde esos dos bits están activos. Para mover una sesión, el motor limpia el propio slot y compara las máscaras de sus estudiantes y docente con el destino.

**Dónde está:** `_rebuild_masks`, `_add_assignment`, `_remove_assignment` y `move`, en `src/uctp_sa/moves.py`.

**Costo:** las máscaras se inicializan una vez al crear `FeasibleMoves`; aplicar o deshacer actualiza solo recursos afectados. Consultar un bit es rápido, aunque la complejidad de un movimiento aún depende de recorrer destinos y salas candidatas.

**Elección y alternativa:** reemplaza parte de la búsqueda con conjuntos ocupados por inspección directa de enteros. Alternativa: reconstruir diccionarios `teacher_busy`, `room_busy` y `student_busy` en cada propuesta.

**Pregunta típica:** ¿Las máscaras sustituyen `is_factible`? No. Aceleran candidatos; `_assignment_conflicts` e `is_factible` siguen verificando restricciones.

## 5.5 Grafo de conflictos

**Qué es:** en sentido práctico, las restricciones forman un grafo implícito: estudiantes, docentes y salas son vértices o recursos; dos sesiones conflictúan si compiten por el mismo recurso y tiempo.

**Ejemplo mínimo:** si sesión S1 y S2 contienen al estudiante E1, existe una arista de conflicto potencial cuando quedan simultáneas.

**Dónde está:** no se construye una clase `Graph`; se representa con conjuntos `teacher_slots`, `room_slots` y `student_slots`, además de `teacher_busy`, `room_busy` y `student_busy`.

**Costo:** detectar conflicto es O(1) promedio por clave consultada; comprobar una solución completa recorre todas las asignaciones y todas las inscripciones de cada sección.

**Elección y alternativa:** no existe biblioteca de grafos. Los conjuntos son una representación más directa para la restricción temporal.

**Pregunta típica:** ¿Es un grafo implementado explícitamente? **NO IMPLEMENTADO** como estructura Graph o matriz de adyacencia. El grafo existe conceptualmente y se materializa por conflictos y recursos.

## 5.6 Histogramas y matrices o índices

**Qué es:** un histograma cuenta cuántos estudiante–día tienen 0, 1, 2, 3, 4 o 5+ clases. Una matriz no se usa como matriz bidimensional completa, aunque `occupied[estudiante][día]` actúa como tabla/nested dictionary.

**Ejemplo mínima real:** semilla 2027 línea base: 434 estudiante–día con cero clases, 533 con una, 359 con dos, 148 con tres, 25 con cuatro y 1 con cinco o más.

**Dónde está:** `verify_solution` y `daily_overload_metrics`; `occupied` en `_windows` es tabla de estudiante por día por conjunto.

**Costo:** llenar el histograma recorre estudiante–día. Consultar una clave promedio O(1). Recorrer todos los estudiantes y días es O(E×D), donde E es estudiantes y D días.

**Elección y alternativa:** un arreglo de contadores sería más compacto, pero el diccionario identifica categorías y facilita JSON. La alternativa con matriz densa existe conceptualmente, pero no se usa para ocupar memoria inútil.

**Pregunta típica:** ¿Hay una matriz estudiante–bloque? No en forma matricial NumPy. Hay tablas anidadas en Python y máscaras separadas; **NO hay dependencia de pandas/numpy** en el algoritmo.

# 6. Algoritmos

## 6.1 Línea base voraz con backtracking

**Qué es:** la línea base construye soluciones asignando secciones en un orden elegido por MRV y candidatos LCV. Usa retroceso limitado y una reparación por expulsión para instancias mayores.

**Ejemplo mínimo:** quedan S1 y S2. S1 solo tiene dos pares válidos; S2 tiene diez. Elige S1 porque tiene menor número de opciones. Luego prueba pares y retrocede si S1 bloquea S2.

**Dónde está:** `build_greedy_baseline`, `available_slots`, `count_distinct_day_pairs`, `build_pairs`, `backtrack`, `repair_partial` en `src/uctp_sa/baseline.py`.

**Elección y alternativa:** MRV reduce el árbol al asignar primero lo restrictivo. LCV ordena candidatos por demanda futura. La alternativa sería asignar secciones en orden aleatorio o por número de sección.

**Por qué es exponencial:** un árbol tiene ramas por pares disponibles y retroceso puede recorrer muchas combinaciones. En el peor caso, n secciones con b candidatos producen aproximadamente O(b^n) configuraciones. El presupuesto limita retrocesos y reinicios para evitar consumo infinito.

**Cambio que hizo escalar:** el código incluye `effective_max_backtracks = min(max_backtracks_per_restart, max(120, 20000 // len(secciones)))`, reinicios máximos 5 y una reparación con expulsión para cuando la asignación queda incompleta. Esta reparación reconstruye propietarios de recursos y puede expulsar secciones conflictivas.

**¿Por qué se colgó en perfil medio?:** El código de línea base anterior o otra ejecución histórica pudo llevar tiempo en backtracking; el cambio implementado incluye reparación y límite temporal. No existe un registro reproducible que permita afirmar la causa exacta ni cuándo ocurrió. Por ello: **NO VERIFICADO** como dato histórico.

**Pregunta típica:** ¿La línea base minimiza ventanas? No. Construye una solución factible con heurísticas. No optimiza una función global de ventanas ni garantiza mínimo.

## 6.2 Simulated Annealing

**Qué es:** SA comienza con una solución, propone cambios, acepta mejoras siempre y puede aceptar empeoramientos con probabilidad menor según temperatura.

**Ejemplo mínimo:** costo actual 100, candidato 105, T=10. Δ=5 y probabilidad `e^(-5/10)=0.6065`. Si el número aleatorio es 0.40, acepta; si es 0.70, rechaza.

**Dónde está:** `simulated_annealing_move`, `src/uctp_sa/sa.py`.

### Temperatura

La temperatura controla cuánta exploración existe. A T=100 acepta casi todo; a T=0.05 casi solo mejoras o movimientos casi iguales.

### Metropolis

Si Δ≤0 acepta. Si Δ>0 acepta con `rng.random() < exp(-Δ/T)`.

### Enfriamiento geométrico

Después de los niveles, `T_nuevo = T_actual × alfa`, con `alfa = (T_final/T0)^(1/(niveles-1))` calculado por `calculate_alpha`.

**Ejemplo:** T0=100, final=0.05, 180 niveles. Alfa es `(0.05/100)^(1/179)≈0.9584`. Después de 200 iteraciones baja a 95.84.

### Calibración de T0

T0 puede ser 100 fijo o calibrada. `calibrate_initial_temperature` prueba 500 movimientos, mide deltas positivos promedio y usa `T0 = promedio / -ln(0.8)`, buscando aceptación inicial estimada cerca de 0.80.

**Ejemplo mínimo:** si el promedio positivo es 5, T0≈5/0.2231≈22.41 y aceptación de Δ=5≈0.80.

### Calibración nueva por tasa de aceptación

Además del modo histórico de 500 propuestas y 80 % de aceptación, existe `calibrate_initial_temperature_acceptance`. Muestrea hasta 2000 propuestas factibles con RNG propio derivado de la semilla, usa bisección y busca que el promedio de `exp(-ΔC/T0)` sea el objetivo, entre 20 % y 30 %.

**Evidencia real:** con objetivo 25 %, T0 fue 4.872542 en perfil bajo y 6.634206 en perfil alto. Los perfiles tuvieron 277 y 19 deltas positivos respectivamente, por lo que no se debe usar la cifra histórica 46.235 como T0 calibrado actual.

**Elección y alternativa:** calibrar automatiza T0. Alternativa es fijar temperatura o ejecutar ensayos previos. En 10 semillas, la diferencia entre configuración a y d no fue significativa.

### Iteraciones por nivel L

Sin calibración proporcional, `L=200`. Con configuración d, `L=10×sesiones` y hay 60 sesiones en perfil bajo (30 secciones × 2), por lo que `L=600`.

**Ejemplo:** 36000 iteraciones, L=200, hay aproximadamente 180 niveles. Con L=600, habría 60 niveles. La reducción real en la descripción oficial se corresponde con este cálculo.

### Criterio de término

El bucle termina al alcanzar `max_iterations`, cancelar, o superar `maximum_seconds`. El tope de segundos es de seguridad, no el criterio principal del experimento oficial. Las soluciones oficiales dijeron `stopped_by=iteration_limit`.

### Traza manual de 3 iteraciones

Suponga costo actual 20 y T=10:

- Iteración 1: candidato costo 18, Δ=-2. Regla Δ≤0 acepta. Nuevo costo 18.
- Iteración 2: candidato 21, Δ=3. Probabilidad e^(-3/10)=0.7408. Si número aleatorio 0.50, acepta; nuevo costo 21.
- Iteración 3: candidato 25, Δ=4. Probabilidad e^(-4/10)=0.6703. Si número aleatorio 0.80, rechaza; conserva 21.

**Pregunta típica:** ¿El mejor resultado puede empeorar? El código guarda una copia separada `best`; aceptar empeoramientos temporales no cambia `best` si el costo no mejora.

## 6.3 Vecindad

**Qué es:** vecindad es el conjunto de pequeños cambios posibles alrededor de una solución. El proyecto propone mover una sesión, intercambiar dos sesiones o reasignar sala.

**Ejemplo mínimo:** mover S1 de Lunes/B1/R1 a Martes/B3/R2. Intercambiar S1 y S2 sus día/bloque/sala. Reasignar solo S1 a R3 si R3 está libre.

**Dónde está:** `FeasibleMoves.move`, `interchange` y `reassign_room`, en `moves.py`.

**Elección y alternativa:** pesos son 55/35/10. La alternativa sería una distribución uniforme o agregar swaps entre secciones. No existe cambio de estudiantes entre secciones paralelas.

**Por qué solo factibles:** `move` filtra disponibilidad docente, docente ocupado, estudiante ocupado y sala libre. Después aplica el cambio y llama a `is_factible`; si falla, deshace. Intercambio y sala aplican una validación completa antes de devolver el movimiento.

**Pregunta típica:** ¿Puede haber conflicto duro al aceptar el movimiento? No por el diseño normal: se valida antes y también `_assignment_conflicts` se revisa después de aplicar. Si aparece, se deshace.

## 6.4 Evaluación incremental y deriva

**Qué es:** delta es el cambio de costo calculado solo sobre estudiantes y días afectados por el movimiento, en lugar de recorrer toda la instancia.

**Ejemplo mínimo:** si una sesión tiene 3 estudiantes y cambia de lunes a miércoles, solo esos tres estudiantes y ambos días pueden modificar ventanas y U. El resto no se recalcula.

**Dónde está:** `incremental_window_cost`, en `src/uctp_sa/sa.py`.

**Elección y alternativa:** el recálculo completo cuesta recorrer todas las asignaciones, inscripciones y estudiantes. El incremental es más rápido, pero puede tener errores si se omite un recurso afectado.

**Auditoría de deriva:** con `audit_every=N`, el código recalcula `_cost_details` completo y compara contra el acumulado. Si la diferencia excede `1e-9`, lanza `SAError`. En el experimento oficial, `audit_every=0` según los JSON revisados, por lo que no hubo auditoría periódica automática de esas corridas. **NO VERIFICADO** que todas las ejecuciones usen el mismo valor.

**Veredicto de validez:** una prueba aplicó 5000 movimientos aleatorios factibles en perfiles bajo y medio y comparó C, V, U y E contra `_cost_details` completo en cada movimiento. Coincidieron exactamente. Por tanto, no hay deriva incremental confirmada en esos componentes y movimientos.

**Pregunta típica:** ¿El incremental calcula E? El código actual calcula todas las ventanas y U con función subset; para E usa el cálculo completo actual dentro de la función, comentado como sujeto a comparación final. Se sincroniza con `_cost_details` después de aceptar. Cualquier afirmación adicional debe contrastarse con el JSON y tests.

## 6.5 Verificador desde cero

**Qué es:** verifica sesión por sesión y agrega conflictos en conjuntos. Luego reconstruye ocupación estudiante–día–bloque y cuenta ventanas y carga.

**Ejemplo mínimo:** si S1 usa R1 a Lunes/B1 y S2 usa R1 al mismo tiempo, `room_slots` contiene la clave y suma 1 conflicto de sala.

**Dónde está:** `verify_solution`, `src/uctp_sa/verifier.py`.

**Elección y alternativa:** recomputar desde cero puede ser más lento que mantener contadores, pero reduce confianza en el estado interno. Es el método usado para resultados oficiales.

**Pregunta típica:** ¿Por qué el verificador cuenta `missing_sessions` y `duplicate_sessions`? Porque el SA puede producir una solución incompleta o repetir una sesión por construcción defectuosa. Ambos son errores duros que deben detectarse.

## 6.6 Complejidad

**Qué es:** complejidad describe cómo crece el trabajo con el tamaño de entrada.

**Ejemplo mínimo:** si hay 300 estudiantes y 60 sesiones, la solución completa recorre los recursos y inscripciones. Si se duplica el perfil, recorrer todo puede crecer y las vecindades tienen más candidatos.

**Dónde está:** `moves.py`, `sa.py` y `_cost_details`.

**Cálculo por iteración:** una iteración genera un movimiento y puede aplicar `is_factible`, que recorre todas las asignaciones. En el peor caso el costo completo recorre todas las asignaciones, inscripciones y estudiantes. Aproximadamente puede ser $O(n+m+s)$, donde n sesiones, m inscripciones y s estudiantes. El filtro de movimiento puede añadir recorridos de candidatos.

**Perfil medio más lento:** tiene 75 secciones, 750 estudiantes, 20 salas frente a 30 secciones, 300 estudiantes y 10 salas. Hay más asignaciones e inscripciones por iteración. Además, las restricciones tienen más combinaciones y la línea base reparadora puede tener más trabajo.

**Pregunta típica:** ¿Se midió complejidad asintótica formalmente? **NO.** Solo se puede describir el recorrido real y razones estructurales. No hay un benchmark formal del perfil alto.

# 7. Estadística

## 7.1 Por qué diez semillas

**Qué es:** una semilla genera una instancia sintética distinta y permite observar variabilidad. Diez pares dan una muestra suficiente para una prueba pareada, aunque no garantizan validez en datos reales.

**Ejemplo mínimo:** semilla 2027 puede reducir 43,35%; semilla 2081 puede reducir 46,53%; el promedio combina 10 resultados pareados.

**Dónde está:** `DEFAULT_SEEDS` y `_summarize`, en `src/uctp_sa/experiment.py`.

**Elección y alternativa:** diez semillas equilibran costo y precisión. Alternativas serían una semilla, tres réplicas o bootstrap. El proyecto usa Wilcoxon y no calcula intervalos de confianza en el resumen oficial.

**Pregunta típica:** ¿Diez semillas son iguales a diez instancias reales? No. Son diez instancias sintéticas generadas con el mismo perfil y parámetros diferentes.

## 7.2 Reducción porcentual

**Qué es:** mide cuánto disminuyen las ventanas respecto de la línea base. Formula `(base-SA)/base×100`.

**Ejemplo real:** 722→409 en semilla 2027 produce `(722-409)/722×100=43.35%`.

**Dónde está:** `_summarize`, en `_run_experiment_impl`, `experiment.py`; y `compare_reports`, `comparison.py`.

**Elección y alternativa:** porcentaje permite comparar semillas con distintos tamaños de ventana. Alternativa sería diferencia absoluta o costo agregado. El proyecto reporta ambas en forma implícita: absolutas en filas y porcentajes agregados.

**Pregunta típica:** ¿Una reducción alta siempre significa mejor horario? No. Debe coexistir con cero conflictos duros. Además, U o E pueden empeorar aunque V baje.

## 7.3 Wilcoxon pareado

**Qué es:** Wilcoxon de rangos con signo compara pares. Ordena los tamaños absolutos de diferencias y usa rangos. Es no paramétrica: no exige distribución normal.

**Ejemplo mínimo:** tres pares tienen diferencias 10, 8 y 12, todos a favor. El test confirma dirección y magnitud relativa, no solo cuántos pares mejoraron.

**Dónde está:** `_summarize`, `src/uctp_sa/experiment.py`, usando `scipy.stats.wilcoxon(..., alternative="two-sided")`.

**Elección y alternativa:** Wilcoxon es apropiado para 10 pares en una métrica mediana/distribución. Alternativa paramétrica sería una prueba t pareada, no usada por no asumir normalidad. También existe sign test menos sensible.

**Pregunta típica:** ¿Por qué n=10 puede producir p=0.001953125? Con 10 diferencias no nulas y todas en una dirección en una prueba bilateral especial, es el menor p posible discreto según el rango; 1/512 = 0.001953125.

**n=5:** con cinco diferencias todas en una dirección, el menor p posible es `1/32=0.03125` teóricamente; dado que el proyecto usa SciPy con tie/zero handling puede reportar 0.0625 en datos con cinco pares. El inventario histórico reporta p=0.0625 para baja 5 semillas. ¿Por qué no 0.03125? Según hipótesis bilateral y regla de empates/exactitud de la implementación, el menor valor observable puede variar. La cifra solicitada 0.0625 corresponde al resultado real de la ejecución agregada. **NO VERIFICADO** el detalle exacto de corrección/ties de esa versión sin ejecutar el test.

**p=0.85:** no significa que las configuraciones sean iguales ni que una tenga probabilidad 85% de ser mejor. Significa que no hay evidencia estadística detectable de diferencia entre diferencias pareadas a= y d= en esa muestra.

## 7.4 Amenazas a validez

- Instancias sintéticas, no reales.
- Perfil medio y alto con pocas pruebas o una semilla.
- Línea base depende de semilla y versión.
- Múltiples métricas: V, U, E, máximo y costo.
- Hardware y tiempo pueden cambiar el registro, pero no 36.000 iteraciones como límite lógico.
- La calibración puede sobreajustar a la misma muestra.
- Wilcoxon no corrige automáticamente múltiples comparaciones.

**Pregunta típica:** ¿Qué haría para fortalecer? Más semillas, más perfiles, datos reales anonimizados, preregistro de métricas, intervalos de confianza y verificación de reproducibilidad distribuida.

# 8. Resultados oficiales reales

## 8.1 Experimento oficial bajo

La ruta vigente es `output/experiments/low-36k-a-d-20261216-010212/low/experiment_summary.json`. Contiene perfil bajo, diez semillas, 36000 iteraciones, `a_original` y `d_calibrated_l10`, y `complete=true` confirmado por el inventario.

| Semilla | Base | a ventanas | a reducción | d ventanas | d reducción | H | E/max, observación |
|---|---:|---:|---:|---:|---:|---:|---|
| 2027 | 722 | 409 | 43.35% | 426 | 41.00% | 0 | d U=405, E=1, máx=5 |
| 2031 | 699 | 445 | 36.34% | 461 | 34.05% | 0 | E=2, máx=5 |
| 2037 | 831 | 566 | 31.89% | 433 | 47.89% | 0 | d E=0, máx=4 |
| 2041 | 719 | 526 | 26.84% | 500 | 30.46% | 0 | E=0, máx=4 |
| 2053 | 811 | 559 | 31.07% | 498 | 38.59% | 0 | E=4, máx=5 |
| 2063 | 764 | 459 | 39.92% | 369 | 51.70% | 0 | d E=1, máx=5 |
| 2069 | 769 | 387 | 49.67% | 547 | 28.87% | 0 | d E=2, máx=5 |
| 2081 | 763 | 408 | 46.53% | 556 | 27.13% | 0 | E=0, máx=4 |
| 2087 | 776 | 553 | 28.74% | 473 | 39.05% | 0 | d E=0, máx=4 |
| 2099 | 687 | 486 | 29.26% | 493 | 28.24% | 0 | d E=3, máx=5 |

| Métrica | a_original | d_calibrated_l10 |
|---|---:|---:|
| Promedio | 36.36% | 36.70% |
| Mínimo | 26.84% | 27.13% |
| Máximo | 49.67% | 51.70% |
| Conflictos duros | 0 en todas | 0 en todas |

Wilcoxon línea base contra mejor configuración: p=0.001953125, estadístico 0. Todas las semillas mejoraron. Wilcoxon `a` contra `d`: p=0.845703125, estadístico 25. No hay diferencia demostrada.

## 8.2 Compactación

**Qué es:** compactación ocurre si se reduce V concentrando clases en menos ventanas o menos días, aumentando U o E.

**Ejemplo real:** semilla 2027 bajó U de 533 a 391 en configuración a, pero E quedó igual en 1 y máximo global igual en 5. En otras semillas d puede aumentar U o E respecto a la línea base; el backend clasifica cuándo E, U o máximo empeoran.

**Dónde está:** reportes `baseline_report.json`, `report.json` y agregados `seed_summary.json`.

**Elección y alternativa:** el proyecto usa penalización E y reporta histogramas. Alternativa sería prohibir más de cuatro clases por día. **No está implementada** esa restricción dura.

**Pregunta típica:** ¿La compacción invalidó el resultado? No por sí sola. Pero demuestra que optimizar V puede producir carga concentrada. Las cifras oficiales deben interpretarse junto a U, E y máximo.

## 8.3 Calibración de T0 sin efecto probado

El experimento oficial obtuvo promedios similares: 36.36% frente a 36.70%. El p=0.85 no rechaza diferencia, pero tampoco prueba equivalencia.

**Pregunta típica:** ¿Entonces la calibración no sirve? No puede afirmarse. Puede requerir más semillas o perfiles para medir su efecto. En el experimento observado no mostró superioridad estadística.

## 8.4 Perfil medio y alto

- Medio 500 iteraciones, una semilla 2027: reducción 10.92%, 1941→1729 ventanas, cero conflictos.
- Medio 36000, una semilla 2027, `a` y `d`: 17.57% y 14.63%; cero conflictos.
- Alto 36000, una semilla 2027: a/b/d llegaron a 2960 ventanas (4.98 %) y c a 2991 (3.98 %); cero conflictos. Wilcoxon **NO CALCULABLE** con una semilla.
- Una corrida opt-in corta alta de 2000 iteraciones llegó a 3006 ventanas (3.499 %) con T0=6.634206 y modo temporariamente infeasible.

**Movilidad alta:** desde la línea base, 91.25 % de las sesiones tenían cero o un destino factible y solo 3.32 % de pares intercambiados muestreados fueron factibles.

**Velocidad:** las máscaras persistentes llevaron el benchmark alto de aproximadamente 28.92 a 48.68 iteraciones por segundo en 500 iteraciones. Aún no supera 300 iteraciones por segundo.

## 8.5 Ejecuciones históricas y limitaciones

El inventario registra ejecuciones previas con 500 iteraciones y ejecuciones limitadas por 180 segundos. La ejecución oficial se eligió por 36000 iteraciones y tope de seguridad 3600 segundos en el código. Las anteriores no sustituyen el resultado oficial.

**Lo que NO demuestran:**

- Que el algoritmo encuentre óptimo global.
- Que funcione igual en datos reales.
- Que 10000, 2 y 3 sean pesos universales.
- Que L=10 sea superior a L=200 con evidencia estadística fuerte.
- Que perfil medio/alto sean representativos.
- Que el algoritmo escala a las 12 instancias o 120 ejecuciones académicas.
- Que el backend y frontend hayan sido validados en despliegue real; existen en el código, pero **NO IMPLEMENTADO** como piloto con datos reales.

# 9. Decisiones de diseño y alternativas

## 9.1 SA frente a búsqueda tabú
SA usa temperatura y Metropolis; tabú prohibiría movimientos recientes mediante memoria. El SA está en `src/uctp_sa/sa.py`; tabú no está implementado. Es más fácil de explicar, pero su rendimiento no fue comparado.

## 9.2 SA frente a algoritmo genético
SA optimiza una solución; un genético mantiene una población y cruza soluciones. Esta representación exigiría cruces factibles y selección. El proyecto no implementó ni comparó esta alternativa.

## 9.3 SA frente a programación entera
Una formulación entera podría buscar o demostrar óptimo con un solver. Python-SA evita esa dependencia externa, pero no ofrece garantías de optimalidad. No está implementada.

## 9.4 Archivos frente a base de datos
Los JSON favorecen trazabilidad y portabilidad. Una base permitiría consultas e índices concurrentes. No está implementada ni se probó el límite de escala del formato plano.

## 9.5 Python frente a Rust
Python permite prototipar rápido; Rust podría reducir tiempo por iteración, pero requeriría reimplementar contratos y paralelismo. No existe benchmark comparativo: la ventaja de Rust es NO VERIFICADA.

# 10. Preguntas de defensa

Las respuestas tienen 3 a 6 líneas y apuntan a evidencia concreta. Si una evidencia no existe, se declara NO VERIFICADO.

### 1. ¿Qué problema resuelve el proyecto?
Resuelve asignar sesiones a días, bloques y salas para minimizar ventanas y carga desigual sin choques duros. El modelo incluye estudiantes, docentes, salas, secciones y disponibilidad. Está en `domain.py`, `generator.py` y `verifier.py`. No resuelve las 12 instancias reales completas: **NO IMPLEMENTADO** en el alcance actual.

### 2. ¿Qué es una ventana?
Es un bloque libre entre la primera y la última clase de un estudiante en un día. Si tiene B1 y B4, B2 y B3 son dos ventanas. Se calcula en `_windows` y nuevamente en `verify_solution`. El primer bloque no ocupado antes de la primera clase no cuenta.

### 3. ¿Por qué es difícil UCTP?
Porque existen muchas asignaciones de sesión–día–bloque–sala y todas comparten recursos. El peor caso crece exponencialmente y el problema exacto no se resuelve por enumeración. En el proyecto conviven 30–120 secciones según perfil. La dificultad se maneja con heurística, no con una prueba de optimalidad.

### 4. ¿Qué es una restricción dura?
Es una regla que una solución no puede romper: choques, aforo, disponibilidad, identidad y días distintos. `verify_solution` cuenta cada tipo desde cero. `is_factible` rechaza movimientos inválidos antes de aceptar. Una solución con un choque tiene 10000 puntos por choque duro en el costo interno.

### 5. ¿Qué es una restricción blanda?
Es una preferencia que se minimiza pero no impide factibilidad. Aquí V, U y E son blandas. La alternativa podría imponer máximo diario o requerir exactamente distribución. En este proyecto E y U son penalizaciones dentro de `_cost_details`.

### 6. ¿Cuál es la función de costo real?
`C=10000·H+V+2U+3E`, con máximo diario 4. Está en `_cost_details`. H domina el costo. V, U y E buscan calidad. Los valores no han sido probados como óptimos: son configuración explícita.

### 7. ¿Por qué H=10000?
Porque separa de forma dominante una solución factible de una infactible. Si V baja 100 unidades pero aparece H=1, el costo aún aumenta 10000. Es una escala arbitraria diseñada para priorizar factibilidad, no el resultado de calibración empírica.

### 8. ¿Por qué w=2 y p=3?
La línea base actual usa w=2 para U y p=3 para E. La documentación interpreta que U penaliza concentración de una sola clase y E penaliza sobrecarga. No hay una calibración que demuestre que 2 y 3 sean óptimos; serían candidatos a ajuste con datos reales.

### 9. ¿Qué es U?
Cuenta estudiante–día con exactamente una clase. La semilla 2027 bajó U de 533 a 391 con configuración a. Se calcula en `_window_metrics` y `daily_overload_metrics`, y se verifica en `verify_solution`. No es exactamente el número de estudiantes con un día ligero, sino estudiante–día.

### 10. ¿Qué es E y qué evita?
Es el exceso de bloques ocupados por estudiante–día sobre el tope 4. Cinco clases producen E=1. Evita que el SA reduzca ventanas concentrando demasiado. La restricción no es dura: E puede subir o bajar según el costo.

### 11. ¿Por qué existe una solución testigo?
Representa una solución conocida generada junto con la instancia sintética. Permite inicializar SA desde una alternativa no construida por la línea base. La separación está en `generate_instance` y `reference_witness.json`. El experimento oficial usa flujo configurable baseline/witness.

### 12. ¿Por qué la línea base es válida?
La línea base construye solo asignaciones disponibles y verifica después con `verify_solution`. En el experimento oficial, sus reportes tienen cero conflictos duros. Además, no importa ni comparte código con la solución testigo.

### 13. ¿La línea base optimiza ventanas?
No. Es voraz con MRV/LCV y backtracking limitado. Mejora factibilidad y búsqueda de asignaciones, no garantiza mínimo de V. Por eso el SA puede mejorar el horario respecto de ella.

### 14. ¿Cómo decide MRV?
MRV elige la sección con menos pares candidatos válidos. El ejemplo mínimo: si una sección tiene dos pares y otra diez, intenta primero la de dos. Esto reduce el árbol probable. Está implementado en `backtrack` con `pair_count`.

### 15. ¿Cómo decide LCV?
Ordena candidatos por demanda futura de docente y bloques. Prefiere opciones que dejan menos restricciones a secciones próximas. Está en el orden por `slot_demand` dentro de `build_greedy_baseline`.

### 16. ¿Por qué puede ser exponencial el backtracking?
Cada sección tiene varias decisiones y retroceder puede probar muchas combinaciones. En peor caso puede recorrer O(b^n). Los límites de retroceso, reinicios y tiempo hacen el programa práctico, pero no garantizan encontrar solución.

### 17. ¿Qué cambio permitió escalar el perfil medio?
El código implementa presupuesto efectivo, reparación por expulsión y límites temporales. No existe una medición histórica verificable del antes, así que no puedo afirmar el porcentaje exacto ni que el cambio resolvió todos los casos.

### 18. ¿Qué es un movimiento factible?
Es un cambio pequeño que mantiene restricciones duras. `move` verifica disponibilidad y ocupaciones, `is_factible` valida toda la solución y el motor vuelve a comprobar `_assignment_conflicts`. Una propuesta inválida se deshace.

### 19. ¿Qué es intercambiar?
Intercambia día, bloque y sala de dos sesiones. Cambia dos asignaciones a la vez y valida la solución completa. Es un movimiento útil para escapar del mínimo local sin cambiar docente o sección.

### 20. ¿Qué es reasignar sala?
Cambia solo la sala de una sesión, manteniendo día y bloque. Es útil si existe aforo compatible y libre. Solo elige salas que cumplen capacidad y no están ocupadas en ese tiempo.

### 21. ¿Por qué solo movimientos factibles?
Reduce el número de soluciones inválidas y evita pagar 10000 por conflictos que pueden descartarse antes. La evaluación incremental también opera sobre soluciones válidas. No elimina la necesidad del verificador independiente.

### 22. ¿Qué es Metropolis?
Es la regla probabilística del SA: mejoras aceptan siempre; empeoramientos aceptan con `exp(-Δ/T)`. Permite escapar mínimos locales. Está implementada directamente con `rng.random()`.

### 23. ¿Qué ocurre si Δ es positivo y grande?
La probabilidad `exp(-Δ/T)` cae. Con T baja, casi no acepta empeoramientos; con T alta, puede aceptar más. Esto convierte exploración temprana en búsqueda conservadora.

### 24. ¿Cómo se enfía?
Geométricamente: `T_nuevo=T×alfa`. `alfa` se calcula para ir desde T0 hasta T_final en el número de niveles. No es enfriamiento aditivo ni aleatorio.

### 25. ¿Cómo se calcula alfa?
`alfa=(T_final/T0)^(1/(niveles-1))`. Con T0=100, T_final=0.05 y 180 niveles, alfa≈0.9584. Puede ser recalibrado si cambia L o max_iterations.

### 26. ¿Qué es T0 y cómo se calibra?
T0 es la temperatura inicial. En modo calibrado se generan 500 propuestas, se promedian deltas positivos y se aplica `T0=promedio/-ln(0.8)`. El objetivo es aceptar aproximadamente 80% de esas propuestas positivas.

### 27. ¿Qué significa calibración sin efecto en el experimento?
Que `a` obtuvo 36.36% y `d` 36.70%, y p=0.8457 no mostró diferencia. No prueba equivalencia ni que una configuración falle. Se necesita más evidencia.

### 28. ¿Qué es L y por qué importa?
L es iteraciones por nivel. A=200 y d=10 por sesión. Más iteraciones por nivel explora a una temperatura antes de bajar. Cambiar L cambia automáticamente la cantidad de niveles y alfa.

### 29. ¿Por qué el tiempo máximo no manda en el experimento oficial?
El límite de tiempo es seguridad. El bucle normal termina por iteraciones. Las soluciones oficiales muestran `stopped_by=iteration_limit`, así que alcanzaron 36000 iteraciones. Ejecuciones cortadas por tiempo no se consideran oficiales.

### 30. ¿Qué es la evaluación incremental?
Es calcular costo de la parte afectada por un movimiento y reemplazar ventanas, U y E parciales. Está en `incremental_window_cost`. Reduce trabajo y requiere auditoría contra costo completo para evitar deriva.

### 31. ¿Cómo se audita la deriva?
Con `audit_every`, se recalcula `_cost_details` completo y se compara con el acumulado. Si supera `1e-9`, se lanza SAError. En el experimento oficial revisado `audit_every=0`; **NO se verificó** auditoría activa en cada corrida histórica.

### 32. ¿Cómo verifica el verificador?
Construye conjuntos de docente, sala y estudiante; cuenta choques y sesiones faltantes o duplicadas. Después ocupa estudiante–día–bloque y calcula ventanas, U, E y máximo. No comparte implementación SA ni mueve soluciones.

### 33. ¿Por qué el verificador no comparte código con el SA?
Para evitar que un error del motor sea usado también en la medición. Independencia no significa ejecución externa, sino implementación separada. Los dos pueden compararse y detectar discrepancias; en el oficial `discrepancy=false` en las filas revisadas.

### 34. ¿Qué es SHA-256 aquí?
Es un hash canónico de la instancia. Convierte claves ordenadas a JSON sin espacios y calcula 64 caracteres hexadecimales. Se guarda en solución y bitácora. Garantiza relación de identidad, no factibilidad ni calidad.

### 35. ¿Qué garantiza la escritura atómica?
Evita que un lector vea un JSON parcialmente escrito. Primero usa temporal, `fsync` y `os.replace`. No garantiza que todo un experimento sea transaccional ni que dos archivos sean reemplazados juntos.

### 36. ¿Qué significa reproducible?
Con misma instancia, semilla, código y parámetros debe producir el mismo contenido lógico salvo campos de tiempo. El test cambia `PYTHONHASHSEED=0/12345` y compara instancia, base y SA. No verificó el experimento completo ni el hardware en detalle.

### 37. ¿Por qué diez semillas?
Permiten observar variabilidad y ejecutar Wilcoxon pareado. Diez no garantizan generalización. También son menos costosas que las 120 ejecuciones académicas previas planeadas. El experimento oficial cumple el objetivo con todas las semillas mejoradas.

### 38. ¿Cómo se calcula Wilcoxon aquí?
Compara ventanas de línea base con la mejor configuración en pares por semilla y luego `a` contra `d`. Usa `scipy.stats.wilcoxon(..., alternative="two-sided")`. Si faltan pares o no hay diferencias, no puede calcularse.

### 39. ¿Por qué la menor p con n=10 es 0.001953125?
Porque en un caso extremo bilateral sin empates y todas las diferencias en una dirección, la prueba tiene una probabilidad discreta mínima de `1/2^10=1/512`. Es una propiedad del rango/signo, no una precisión general del efecto.

### 40. ¿Qué significa p=0.001953125?
Que bajo la hipótesis nula es muy poco probable observar esa distribución si no hubiera dirección sistemática. En el oficial, todas las diez configuraciones mejoraron respecto de la base. No demuestra tamaño mínimo ni causalidad fuera de las instancias sintéticas.

### 41. ¿Por qué n=5 puede dar 0.0625?
Con pocos pares, el conjunto de signos/rangos tiene pocas combinaciones y la bilateralidad eleva la probabilidad mínima. El inventario histórico reporta 0.0625 con cinco semillas. Es posible que empates o implementación exacta cambien el valor.

### 42. ¿Cómo interpretar p=0.845703125 entre a y d?
No hay evidencia estadística detectable de diferencia entre las dos configuraciones. No significa que sean idénticas ni que no haya diferencia práctica. Las medias 36.36 y 36.70 están muy próximas.

### 43. ¿Qué muestran los resultados oficiales?
Diez instancias sintéticas bajas mejoraron respecto de base, con promedios entre 36.36 y 36.70 y cero conflictos. También hay variación por semilla y Wilcoxon fuerte contra base. La calibración no supera demostrablemente a a.

### 44. ¿Qué no demuestra el resultado?
No demuestra óptimo, datos reales, superioridad estadística entre a y d, ni escalabilidad medio/alta. Medio tiene una semilla y alto no tiene resumen oficial completo.

### 45. ¿Qué pasaría con datos reales?
Habría restricciones no generadas, horarios reales, preferencias y disponibilidad irregular. El modelo puede necesitar datos reales, validaciones adicionales y pesos recalibrados. No se puede afirmar rendimiento hasta probarlos.

### 46. ¿Qué fallas tiene el proyecto?
El generador es sintético, el perfil medio/alto está poco probado, no se audita toda corrida oficial por defecto y algunas cifras históricas son incompletas. Además, no hay garantía de óptimo ni piloto real. Son límites explícitos del alcance.

### 47. ¿Por qué SA y no tabú o genética?
SA ofrece una implementación simple con aceptación probabilística y temperatura. Tabú añadiría memoria y criterios complejos; genética requeriría población y cruce factible. Ninguna alternativa fue implementada ni comparada con evidencia del proyecto.

### 48. ¿Por qué no usar programación entera?
Un solver exacto podría manejar el problema formal, pero no está instalado ni integrado. La prioridad fue una demostración ejecutable y auditable de heurística. No se puede afirmar que el SA sea mejor que un solver exacto.

### 49. ¿Por qué archivos en vez de base de datos?
Los archivos permiten portabilidad, trazabilidad y reproducibilidad sin infraestructura adicional. Una base de datos facilitaría consultas concurrentes, pero no está implementada. El proyecto es adecuado para prototipo, no demostrado para operación masiva.

### 50. ¿Por qué Python?
Python permite validar contratos, leer JSON y modificar algoritmos rápidamente. No se conoce el costo relativo frente a Rust. No se realizó benchmark comparativo, por lo que **NO VERIFICADO**.

### 51. ¿Qué harías con más tiempo?
Agregar perfiles medio/alto con varias semillas, auditoría incremental activa, validación con datos reales, comparar alternativas y registrar intervalos de confianza. También automatizar PRNG y hash seed en el experimento, no solo en tests.

### 52. ¿Qué harías si el jurado pide el número exacto de una corrida?
Cito la carpeta, semilla, configuración y JSON exacto. Por ejemplo semilla 2027 en `low/.../seed-2027/a_original/report.json`; no mezclo resultados antiguos de 500 o 180 segundos con el experimento oficial.

### 53. ¿Cuál sería la defensa final?
El proyecto es un prototipo auditable que separa generación, línea base, SA y verificación. En el experimento oficial bajo reduce ventanas con cero conflictos. También admito límites: datos sintéticos, no óptimo global, perfil medio con una semilla y alto sin resultados completos.

# 11. Material rápido

## 11.1 Glosario de 40 términos

1. **UCTP:** asignación de sesiones universitarias a tiempos y recursos.
2. **Sesión:** unidad semanal asociada a una sección y número.
3. **Sección:** curso impartido por un docente y con estudiantes inscritos.
4. **Bloque:** intervalo horario identificado por inicio y fin.
5. **Ventana:** bloque libre entre primera y última clase de un estudiante en un día.
6. **Restricción dura:** regla obligatoria cuyo incumplimiento hace infactible la solución.
7. **Restricción blanda:** preferencia penalizada en el costo.
8. **H:** número de conflictos duros.
9. **V:** ventanas totales.
10. **U:** estudiante–día con exactamente una clase.
11. **E:** exceso de clases sobre el tope diario.
12. **C:** costo compuesto del horario.
13. **Heurística:** método práctico que busca soluciones buenas sin garantizar óptimo.
14. **Backtracking:** deshacer decisiones para probar otras ramas.
15. **MRV:** elegir primero la variable con menos opciones.
16. **LCV:** elegir primero la opción que deja más opciones futuras.
17. **Mínimo local:** solución mejor que vecinos cercanos, no necesariamente global.
18. **Vecindad:** conjunto de cambios pequeños alrededor de una solución.
19. **Mover:** cambiar día/bloque/sala de una sesión.
20. **Intercambiar:** cambiar asignaciones temporales/salas entre dos sesiones.
21. **Reasignar sala:** cambiar únicamente la sala de una sesión.
22. **Temperatura:** parámetro que controla aceptación de empeoramientos.
23. **Metropolis:** regla probabilística de aceptación del SA.
24. **Delta (Δ):** diferencia de costo candidato menos costo actual.
25. **Alfa:** factor geométrico de enfriamiento.
26. **T0:** temperatura inicial.
27. **Tf:** temperatura final objetivo.
28. **L:** iteraciones por nivel de temperatura.
29. **Término:** condición que detiene el algoritmo.
30. **Semilla:** número que controla generación y azar reproducible.
31. **Wilcoxon:** prueba no paramétrica pareada de rangos con signo.
32. **p-valor:** evidencia frente a una hipótesis nula bajo supuestos del test.
33. **SHA-256:** huella criptográfica de un documento canónico.
34. **Escritura atómica:** reemplazo indivisible de un archivo desde temporal.
35. **Pydantic:** biblioteca de validación de modelos Python.
36. **JSON Schema:** descripción estructural de documentos JSON.
37. **Migración:** transformación explícita de una versión de documento a otra.
38. **Histograma:** conteo de frecuencia por categoría de carga.
39. **Métrica incremental:** costo calculado solo sobre recursos afectados.
40. **Deriva:** diferencia entre costo incremental acumulado y costo recalculado completo.

## 11.2 Resumen oral breve

**30 segundos:** UCTP asigna sesiones a tiempo y sala con restricciones duras y métricas blandas. El proyecto separa generación, línea base, SA y verificación. Diez semillas bajas redujeron ventanas con cero conflictos, pero siguen siendo datos sintéticos.

**2 minutos:** El costo es `10000H+V+2U+3E`. La línea base usa MRV/LCV y backtracking; el SA mueve, intercambia y reasigna salas con Metropolis y enfriamiento. El verificador recalcula desde cero. A obtuvo 36.36% promedio y d 36.70%; Wilcoxon dio p=0.00195 contra base y p=0.8457 entre configuraciones.

**5 minutos:** Explico el flujo completo, la incrementalidad y la auditoría, presento los resultados bajo/medio/alto y declaro límites: óptimo no probado, perfil medio con una semilla, perfil alto incompleto, pesos no calibrados y alternativas no comparadas.
