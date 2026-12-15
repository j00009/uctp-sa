# Manual breve de usuario — UCTP-SA

Este manual sirve para comprobar de extremo a extremo las capacidades disponibles actualmente del prototipo.

## 1. Activar el entorno

Desde la carpeta del proyecto:

```bash
source .venv/bin/activate
```

## 2. Ejecutar las pruebas

```bash
pytest -q
```

Una ejecución correcta muestra que el generador, el contrato, el verificador, la línea base, SA y la comparación están funcionando.

## 3. Generar una instancia

Ejemplo con perfil bajo y grilla UCTM:

```bash
uctp-sa generate --profile low --seed 1001 --grid config/grids/uctm-reference.json --output output/manual
```

Archivos generados:

- `output/manual/instance.json`: datos del problema.
- `output/manual/reference_solution.json`: solución testigo del generador.

La solución testigo solo demuestra que la instancia es resoluble. No debe usarse como línea base del experimento.

## 4. Construir la línea base voraz

```bash
uctp-sa baseline --instance output/manual/instance.json --output output/manual/baseline_solution.json
```

Este horario se construye independientemente mediante la heurística voraz. No utiliza `reference_solution.json`.

## 5. Verificar una solución

Para verificar la solución testigo:

```bash
uctp-sa verify --instance output/manual/instance.json --solution output/manual/reference_solution.json --output output/manual/reference_report.json
```

Para verificar la línea base:

```bash
uctp-sa verify --instance output/manual/instance.json --solution output/manual/baseline_solution.json --output output/manual/baseline_report.json
```

Un resultado correcto contiene:

- `feasible: true`
- `hard_conflicts: 0`
- `issues: []`
- Total y promedio diario de ventanas

El verificador recalcula todo desde el JSON. No comparte el costo ni el motor SA.

## 6. Ejecutar Simulated Annealing

Para ejecutar desde la línea base:

```bash
uctp-sa sa --instance output/manual/instance.json --init baseline --output output/manual/sa_baseline.json --seed 101 --seconds 180 --iterations 36000 --curve-interval 200 --w 2
```

Para ejecutar desde la solución testigo del generador:

```bash
uctp-sa sa --instance output/manual/instance.json --init witness --output output/manual/sa_witness.json --seed 101 --seconds 180 --iterations 36000 --curve-interval 200 --w 2
```

También se puede conservar la sintaxis explícita anterior:

```bash
uctp-sa sa --instance output/manual/instance.json --initial output/manual/baseline_solution.json --output output/manual/sa_solution.json --seed 101 --seconds 180 --iterations 36000 --curve-interval 200 --w 2
```

`--iterations` controla el número máximo reproducible de iteraciones. `--seconds` funciona como límite de seguridad. `--curve-interval` define cada cuántas iteraciones se registra costo y temperatura.

## 7. Verificar el resultado SA

```bash
uctp-sa verify --instance output/manual/instance.json --solution output/manual/sa_solution.json --output output/manual/sa_report.json
```

Debe comprobarse que:

- No existan conflictos duros.
- Todos los aforos estén respetados.
- Todos los docentes estén disponibles.
- Todas las sesiones estén asignadas exactamente una vez.

## 8. Comparar antes y después

```bash
uctp-sa compare --instance output/manual/instance.json --baseline output/manual/baseline_report.json --optimized output/manual/sa_report.json --output output/manual/comparison.json
```

El reporte compara:

- Ventanas totales.
- Promedio diario de ventanas por estudiante.
- Conflictos duros.
- Reducción absoluta.
- Reducción porcentual.
- Cumplimiento del objetivo del 10 %.

## 9. Generación personalizada

```bash
uctp-sa generate --profile custom --sections 12 --students 100 --teachers 8 --rooms 6 --sessions-per-section 2 --days 5 --blocks-per-day 6 --seed 2026 --output output/custom
```

## 10. Lista de comprobación rápida

- [ ] Las pruebas pasan.
- [ ] Se genera `instance.json`.
- [ ] Se genera la solución testigo sin usarla como línea base.
- [ ] Se construye `baseline_solution.json`.
- [ ] La línea base tiene cero conflictos.
- [ ] SA produce una solución completa.
- [ ] La solución SA tiene cero conflictos.
- [ ] Se generan reportes antes y después.
- [ ] La reducción porcentual es visible en `comparison.json`.

## 11. Funciones pendientes

Todavía no forman parte de la implementación actual:

- Intercambios de sesiones.
- Reasignación independiente de salas.
- Recalculo incremental completo.
- Varias réplicas y análisis estadístico.
- Integración con Express y Angular.

## Experimento comparativo de calibración

Ejecutar las cinco semillas oficiales con 36.000 iteraciones:

```bash
uctp-sa experiment --profile low --seeds 5 --iterations 36000 --init baseline
```

El experimento conserva una solución y un reporte independiente por semilla y configuración. La tabla se construye siempre desde `verify_solution`, no desde el costo interno de SA.
