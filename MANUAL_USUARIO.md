# Manual de usuario — UCTP-SA

Este manual explica cómo instalar, ejecutar y interpretar el prototipo integrado después de los Prompts A y B.

## 1. Alcance real

UCTP-SA permite:

- generar instancias sintéticas y soluciones testigo;
- construir una línea base voraz independiente;
- optimizar con Simulated Annealing;
- verificar restricciones duras y métricas desde archivos JSON;
- comparar línea base y solución optimizada;
- consultar ventanas y ocupación por estudiante y día;
- ejecutar experimentos multisemilla y sensibilidad de temperatura;
- exportar JSON Schemas;
- registrar progreso, cancelación y trazabilidad.

El prototipo no contiene todavía las 12 instancias reales ni las 120 corridas académicas completas. Express y Angular están fuera del alcance actual.

## 2. Instalar y activar

Desde la raíz del proyecto:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
uctp-sa --help
pytest -q
```

Una ejecución correcta permite importar Pydantic, usar la CLI y ejecutar toda la suite.

## 3. Flujo recomendado paso a paso

### Paso 1: generar una instancia

Ejemplo bajo con la grilla UCTM:

```bash
uctp-sa generate --profile low --seed 2027 --grid config/grids/uctm-reference.json --output output/manual
```

Se crean:

- `output/manual/instance.json`: instancia completa;
- `output/manual/reference_solution.json`: solución testigo factible.

La solución testigo solo demuestra resolubilidad. No debe utilizarse como línea base científica.

Para generación personalizada:

```bash
uctp-sa generate --profile custom --sections 12 --students 100 --teachers 8 --rooms 6 --sessions-per-section 2 --days 5 --blocks-per-day 6 --availability-ratio 0.85 --enrollments-min 2 --enrollments-max 5 --seed 2026 --output output/custom
```

### Paso 2: construir la línea base

```bash
uctp-sa baseline --instance output/manual/instance.json --output output/manual/baseline_solution.json --seed 2027
```

`baseline_solution.json` se construye con una heurística independiente. No usa la solución testigo.

### Paso 3: verificar la línea base

```bash
uctp-sa verify --instance output/manual/instance.json --solution output/manual/baseline_solution.json --output output/manual/baseline_report.json
```

Este comando crea dos archivos:

- `baseline_report.json`: métricas globales;
- `baseline_report_students.json`: detalle por estudiante y día.

Nota: `verify` deriva el nombre del reporte por estudiante a partir del nombre indicado en `--output`, usando `<nombre-base>_students.json`. Por ejemplo:

- `--output baseline_report.json` crea `baseline_report_students.json`;
- `--output sa_report.json` crea `sa_report_students.json`.

Si existe un archivo antiguo `report_students.json`, puede conservarse como artefacto anterior: vuelve a ejecutar `verify` para generar el archivo correspondiente al nombre actual.

Si se usa `--output sa_report.json`, el detalle se escribirá como `sa_report_students.json`.

### Paso 4: ejecutar el SA

Desde la línea base:

```bash
uctp-sa sa --instance output/manual/instance.json --initial output/manual/baseline_solution.json --output output/manual/sa_solution.json --seed 101 --seconds 180 --iterations 36000 --curve-interval 200 --w 2 --p 3 --audit-every 500
```

Desde la solución testigo:

```bash
uctp-sa sa --instance output/manual/instance.json --init witness --output output/manual/sa_witness.json --seed 101 --seconds 180 --iterations 36000
```

Parámetros principales:

- `--seed`: reproducibilidad del recorrido aleatorio;
- `--seconds`: límite máximo de tiempo;
- `--iterations`: límite máximo reproducible de iteraciones;
- `--curve-interval`: frecuencia de la curva de temperatura/costo;
- `--w`: peso de los días con una sola clase `U`;
- `--p`: peso del exceso diario `E`;
- `--audit-every N`: recalcula el costo completo cada `N` iteraciones; `0` lo desactiva. Ante discrepancia, aborta.
- `--move-move`, `--move-interchange`, `--move-room`: pesos relativos de los movimientos.

El SA guarda `sa_solution.json` y normalmente `sa_solution.json` junto a `bitacora.json` en el mismo directorio.

### Paso 5: verificar la solución SA

```bash
uctp-sa verify --instance output/manual/instance.json --solution output/manual/sa_solution.json --output output/manual/sa_report.json
```

Archivos resultantes:

- `sa_report.json`: métricas globales;
- `sa_report_students.json`: detalle por estudiante;
- `bitacora.json`: creada por el comando SA, no por `verify`.

### Paso 6: comparar resultados reales

Para que la comparación use los datos reales y no una fixture:

```bash
uctp-sa compare --instance output/manual/instance.json --baseline output/manual/baseline_report.json --optimized output/manual/sa_report.json --baseline-solution output/manual/baseline_solution.json --optimized-solution output/manual/sa_solution.json --baseline-students output/manual/baseline_report_students.json --optimized-students output/manual/sa_report_students.json --output output/manual/comparison.json --w 2 --p 3 --tope-diario 4
```

Si se omiten los archivos por estudiante, el comando puede reconstruirlos a partir de las soluciones.

## 4. Interpretación de los resultados

### Conflictos duros

Deben ser cero:

- choques de estudiante;
- choques de docente;
- choques de sala;
- aforo insuficiente;
- docente no disponible;
- sesiones faltantes o duplicadas;
- sesiones desconocidas;
- sesiones de una sección en días repetidos;
- docente distinto al de la sección.

El objetivo operativo es `feasible: true` y `hard_conflicts: 0`.

### Ventanas `V`

Una ventana es un bloque libre situado entre la primera y la última clase de un estudiante en un mismo día.

`windows.total` informa la suma global de ventanas. `daily_average_per_student` es el promedio global sobre estudiantes y días.

### Días con una sola clase `U`

`U` cuenta estudiante-día en los que hay exactamente una clase. Un valor alto puede indicar fragmentación excesiva.

### Sobrecarga diaria `E`

`E` suma, para cada estudiante y día, el exceso sobre el tope suave:

```text
E = suma(max(0, clases_del_día - tope_diario))
```

Con el valor recomendado `tope_diario = 4`:

- 4 clases: exceso 0;
- 5 clases: exceso 1;
- 6 clases: exceso 2.

El costo interno usa:

```text
cost = 10000 * conflictos_duros + V + w * U + p * E
```

Valores actuales: `w = 2`, `p = 3`, `tope_diario = 4`.

### Histograma

Los reportes incluyen `0`, `1`, `2`, `3`, `4` y `5+` clases por estudiante-día. Permite detectar concentración artificial de carga.

### Máximo de clases por día

`maximum_classes_per_student_day` indica la mayor carga de un estudiante en un día dentro de esa solución.

### Reporte por estudiante

`report_students.json` contiene, para cada estudiante:

```json
{
  "id": "EST0001",
  "ventanas_total": 5,
  "dias_con_una_clase": 2,
  "exceso_sobre_tope": 0,
  "max_clases_dia": 2,
  "dias": {
    "JUEVES": {
      "bloques_ocupados": [
        {
          "bloque": "B1",
          "seccion": "SEC0015",
          "sala": "R0001"
        }
      ],
      "n_clases": 1,
      "ventanas": 0
    }
  }
}
```

Cada entrada `dias` contiene:

- los bloques ocupados;
- la sección y sala de cada clase;
- el número de clases del día;
- las ventanas calculadas ese día.

El reporte real no es solo “3 ventanas, 1 día con una clase”: esos valores son agregados. El detalle por día está dentro de `dias`.

### Archivo `comparison.json`

Debe interpretarse como comparación de soluciones reales que tengan:

- la misma `instance.json`;
- la misma identidad de instancia;
- reportes independientes;
- cero conflictos duros.

Campos principales:

- `baseline.windows_total` y `optimized.windows_total`;
- `comparison.V` y `comparison.V_optimized`;
- `comparison.U` y `comparison.U_optimized`;
- `comparison.E` y `comparison.E_optimized`;
- `comparison.reduccion_absoluta`;
- `comparison.porcentaje_reduccion`;
- `comparison.veredicto_10_por_ciento`;
- `students_improved`, `students_worsened`, `students_equal`;
- `estudiantes.ventanas`;
- `estudiantes.costo_individual`;
- `estudiantes.10_mas_perjudicados`.

Una comparación como `30 → 4`, `86,67 %` puede provenir de una fixture pequeña. No constituye un resultado científico del perfil real. Deben usarse resultados de semilla e instancia reales, conservados en `output/experiments/` o una ejecución manual con archivos propios.

La reducción porcentual es:

```text
(baseline_windows - optimized_windows) / baseline_windows * 100
```

Solo debe anunciarse cumplimiento de la meta del 10 % si proviene de reportes independientes y la solución optimizada tiene cero conflictos duros.

## 5. Contratos y trazabilidad

### Contratos Pydantic v1.0

Los documentos JSON usan:

- `schema_version: "1.0"`;
- `generated_by: "uctp-sa"`;
- `created_at` en UTC;
- campos sin propiedades extra no contempladas.

Los documentos v0.1 pueden migrarse al leer y se escriben nuevamente como v1.0.

### Identidad de instancia

Las soluciones contienen:

- `instance_id`;
- `instance_sha256`.

El hash usa JSON canónico con claves ordenadas y separadores compactos. Antes de comparar o verificar se puede comprobar que solución e instancia sean compatibles.

### Exportar JSON Schemas

```bash
uctp-sa schema export --out schemas/
```

Se generan esquemas para instancia, solución, reportes, comparación, resumen de experimento, bitácora y progreso.

### Bitácora

El SA escribe `bitacora.json` junto a la solución. Contiene:

- commit Git;
- estado sucio o limpio del repositorio;
- versión del paquete;
- versión de Python;
- semilla;
- parámetros efectivos;
- hash SHA-256 de la instancia.

Debe conservarse junto con la solución y el reporte para reproducir o auditar una ejecución.

## 6. Progreso y cancelación

Para ejecutar SA con progreso observable:

```bash
uctp-sa sa --instance output/manual/instance.json --initial output/manual/baseline_solution.json --output output/manual/sa_solution.json --iterations 36000 --seconds 180 --progress-file output/manual/progreso.json --progress-every 500
```

`progreso.json` puede ser inspeccionado mientras el proceso corre. El estado incluye iteración, costo actual, mejor costo, temperatura y tiempo transcurrido.

Para cancelar de manera segura:

```bash
uctp-sa sa --instance output/manual/instance.json --initial output/manual/baseline_solution.json --output output/manual/sa_solution.json --iterations 36000 --seconds 180 --cancel-file output/manual/cancelar.txt
```

Crear el archivo durante la ejecución solicita cancelación y mantiene guardada la mejor solución encontrada.

En Linux o macOS también es posible cancelar el proceso; en Windows se recomienda el mecanismo de `--cancel-file`.

## 7. Auditoría del costo incremental

Para detectar divergencias entre el costo incremental y el costo recalculado desde cero:

```bash
uctp-sa sa --instance output/manual/instance.json --initial output/manual/baseline_solution.json --output output/manual/sa_audit.json --iterations 2000 --seconds 30 --audit-every 100
```

La auditoría registra `max_cost_discrepancy` en los metadatos SA. Ante una diferencia mayor que `1e-9`, la ejecución aborta.

Usar `--audit-every 0` desactiva esta comprobación.

## 8. Experimentos multisemilla

El diseño oficial usa diez semillas:

```text
2027, 2031, 2037, 2041, 2053, 2063, 2069, 2081, 2087, 2099
```

Comando completo de perfil bajo:

```bash
uctp-sa experiment --profile low --seeds 10 --iterations 36000 --init baseline --medium-seeds 2103 2111 2129 --high-seeds 2137 --sensitivity
```

Cada ejecución nueva usa una ruta descriptiva que incluye perfil, iteraciones, inicialización, configuraciones y timestamp. Ejemplo:

```text
low-36k-baseline-a-d-20261216-010212
```

Se puede asignar un identificador personalizado:

```bash
uctp-sa experiment --profile low --seeds 10 --iterations 36000 --init baseline --configs a,d --name "validacion final"
```

El nombre personalizado se normaliza y conserva el timestamp para evitar colisiones. Dentro de la raíz de cada ejecución se crea `experiment_metadata.json` con estado (`running`, `completed`, `failed`, `interrupted` cuando sea detectable), semillas, iteraciones, inicialización, configuraciones, duración y referencias Git disponibles.

Los archivos históricos con nombres temporales siguen siendo válidos y descubribles. La migración aprobada solo renombró los cinco experimentos completos y conservó los parciales y agregados.

El experimento ejecuta las configuraciones:

- `a_original`: `T0 = 100`, sin calibrar;
- `b_calibrated`: `T0` calibrada, sin longitud proporcional;
- `c_calibrated_l`: `T0` calibrada y `L = k × 50`;
- `d_calibrated_l10`: `T0` calibrada y `L = k × 10`.

También genera:

- perfil medio con tres semillas;
- perfil alto con una semilla;
- sensibilidad de `T_final` entre `0.05` y `0.20`;
- comparación pareada con Wilcoxon.

Una ejecución en segundo plano puede conservarse así:

```bash
nohup uctp-sa experiment --profile low --seeds 10 --iterations 36000 --init baseline --sensitivity > experimento_low.log 2>&1 &
```

Archivos principales:

- `output/experiments/low/experiment_summary.json`;
- `output/experiments/low/sensitivity_summary.json`;
- `output/experiments/low/seed-<semilla>/instance.json`;
- `output/experiments/low/seed-<semilla>/baseline_solution.json`;
- `output/experiments/low/seed-<semilla>/baseline_report.json`;
- `output/experiments/low/seed-<semilla>/seed_summary.json`;
- `output/experiments/low/seed-<semilla>/<config>/solution.json`;
- `output/experiments/low/seed-<semilla>/<config>/report.json`.

No mezclar resúmenes creados con un número distinto de iteraciones ni con instancias o semillas diferentes.

## 9. Códigos de salida

| Código | Significado |
|---:|---|
| 0 | éxito |
| 1 | error inesperado |
| 2 | identidad o entrada inválida |
| 3 | solución inicial infactible |
| 4 | se alcanzó el límite de tiempo y se guardó una solución válida |
| 5 | ejecución cancelada y mejor solución guardada |

Para errores estructurados:

```bash
uctp-sa --json-errors sa --instance output/manual/instance.json --initial output/manual/baseline_solution.json --output output/manual/sa_solution.json
```

## 10. Pruebas

```bash
pytest -q
```

Después de integrar cambios en contratos o reportes:

```bash
uctp-sa schema export --out schemas/
pytest -q
```

Una modificación no debe considerarse cerrada hasta que los contratos, el verificador, el SA, la CLI y las pruebas pasen juntas.

## 11. Lista de comprobación final

- [ ] El entorno `.venv` está instalado.
- [ ] `pytest -q` pasa.
- [ ] Se conoce la semilla de generación y la semilla SA.
- [ ] Línea base y SA usan exactamente la misma `instance.json`.
- [ ] Se conservaron `baseline_solution.json` y `sa_solution.json`.
- [ ] Ambos reportes tienen cero conflictos duros.
- [ ] Se revisó `V`, `U`, `E`, máximo de clases y histograma.
- [ ] Se abrió `baseline_report_students.json` y `sa_report_students.json` para revisar las entradas `dias`.
- [ ] `comparison.json` proviene de una corrida real, no de una fixture.
- [ ] Se conservó `bitacora.json` y su hash de instancia.
- [ ] Para resultados científicos se indica perfil, semillas, iteraciones, topes y temperatura final.
