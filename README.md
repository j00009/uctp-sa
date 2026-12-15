# UCTP-SA — Prototipo 0.1

Primera entrega ejecutable: generador de instancias sintéticas con perfiles predefinidos y configuración personalizada.

## Alcance de esta versión

- Genera una grilla configurable (días y bloques).
- Genera estudiantes, docentes, salas, secciones, sesiones, inscripciones y disponibilidad docente.
- Crea internamente una asignación de referencia factible para comprobar que la instancia generada tiene al menos una solución.
- Exporta `instance.json` y `reference_solution.json`.
- Usa semillas para que una misma configuración produzca los mismos archivos.
- No implementa todavía la línea base voraz ni Simulated Annealing.

La solución de referencia es un certificado de factibilidad del generador; no es el resultado del optimizador.

## Requisitos

Python 3.10 o superior. No se necesitan dependencias externas para ejecutar el generador.

## Instalación en Linux

```bash
cd uctp-sa-prototype
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Generar con un perfil

```bash
uctp-sa generate --profile low --seed 1001 --output output/low-1001
uctp-sa generate --profile medium --seed 1004 --output output/medium-1004
uctp-sa generate --profile high --seed 1008 --output output/high-1008
```

Perfiles incluidos (basados en el contexto del proyecto):

| Perfil | Secciones | Estudiantes | Docentes | Salas |
|---|---:|---:|---:|---:|
| low | 30 | 300 | 15 | 10 |
| medium | 75 | 750 | 35 | 20 |
| high | 120 | 1200 | 55 | 30 |

## Generación personalizada

```bash
uctp-sa generate --profile custom \
  --sections 30 --students 300 --teachers 15 --rooms 10 \
  --sessions-per-section 2 --days 5 --blocks-per-day 6 \
  --seed 1001 --output output/custom-1001
```

También puedes cambiar la grilla con un archivo JSON:

```bash
uctp-sa generate --profile custom \
  --sections 12 --students 100 --teachers 8 --rooms 6 \
  --grid config/grids/uctm-reference.json \
  --seed 2026 --output output/prueba-grilla
```

## Estructura de salida

```text
output/prueba/
├── instance.json
└── reference_solution.json
```

`instance.json` contiene el problema sin asignaciones de horario. `reference_solution.json` contiene una asignación factible generada internamente para verificar que el generador construyó una instancia resoluble.

## Contrato JSON v0.1

- `days`: identificadores ordenados de los días.
- `time_blocks`: bloques con `id`, `start`, `end`.
- `sessions`: sesiones semanales que deben asignarse; cada sección tiene N sesiones.
- `teacher_availability`: pares docente/día/bloque permitidos.
- `enrollments`: pares estudiante/sección.
- `sections`: capacidad de matrícula y docente responsable.
- `rooms`: capacidad física.

La grilla no está codificada en el motor: viaja dentro de cada instancia.

## Validación y pruebas

```bash
pytest
```

## Próximas entregas

1. Formalizar/estabilizar el contrato de datos y agregar validación de esquema.
2. Implementar el verificador independiente.
3. Implementar la línea base voraz.
4. Implementar SA (mover e intercambiar sesiones).
5. Integrar Express y Angular.
