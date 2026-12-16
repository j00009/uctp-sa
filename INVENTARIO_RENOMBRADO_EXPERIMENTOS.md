# Inventario para renombrado de experimentos históricos

Fecha de auditoría: 2026-12-16

**Estado: borrador sin aplicar.** No se renombró ni modificó ningún directorio ni resultado histórico durante esta auditoría.

## Criterios usados

- Los datos principales provienen de `experiment_summary.json`, `seed_summary.json`, `solution.json`, `report.json`, `baseline_report.json` e `instance.json` existentes.
- Los nombres propuestos son candidatos, no decisiones de migración.
- No se infiere inicialización (`baseline` o `witness`) cuando el resumen no la registra directamente.
- Los directorios sin resumen completo se marcan como parciales o pendientes cuando el estado no puede confirmarse.

| Directorio actual | Nombre propuesto | Evidencia y parámetros reales | Resultados principales | Confianza | Información faltante / estado |
|---|---|---|---|---|---|
| `output/experiments/20261215-213101/` | `low-500-a-d-20261215-213101` | Resumen completo: perfil `low`, semillas `[2027, 2031]`, 500 iteraciones, configuraciones `a_original` y `d_calibrated_l10`, `complete=true`. Las soluciones registran `stopped_by=iteration_limit`. | Config. `a`: reducción promedio 25.24%, mínimo 23.61%, máximo 26.87%. Config. `d`: promedio 9.04%, mínimo 7.06%, máximo 11.02%. Veredicto 10% verdadero; mejor: `a_original`. p Wilcoxon base vs mejor 0.5; p a vs d 0.5. | Media-alta | Inicialización no registrada en el resumen. Objetivo exacto no registrado en un log externo. |
| `output/experiments/20261215-213233/` | `low-500-a-d-20261215-213233` | Resumen completo: perfil `low`, semillas `[2027, 2031]`, 500 iteraciones, configuraciones `a_original` y `d_calibrated_l10`, `complete=true`. Resultados y nombre del directorio coinciden con otra ejecución distinta por timestamp. | Igual que `20261215-213101`: `a` promedio 25.24%, `d` promedio 9.04%; veredicto verdadero; mejor `a_original`. p base vs mejor 0.5; p a vs d 0.5. | Media-alta | Inicialización no registrada; objetivo y origen de la repetición no constan. |
| `output/experiments/20261215-213302/` | `PENDIENTE-CLASIFICACION-20261215-213302` | Ejecución parcial sin `experiment_summary.json` ni `seed_summary.json`. Contiene perfil `low`, semillas parciales y soluciones para `d_calibrated_l10` y una solución `a_original`. Las soluciones revisadas registran `stopped_by=time_limit` y aproximadamente 180 segundos reales. | Se encontraron resultados parciales de d en semillas 2027, 2031, 2037 y a en 2099; no se puede calcular un resumen completo sin asumir datos. | Baja-media | Falta resumen, semillas completas, iteraciones configuradas, estado final, inicialización y configuración completa. No se considera candidato descriptivo definitivo. |
| `output/experiments/20261215-214330/` | `PENDIENTE-CLASIFICACION-20261215-214330` | Ejecución parcial sin `experiment_summary.json` ni `seed_summary.json`. Contiene perfil `low`, solución `a_original` para algunas semillas y baseline/instancia en más semillas. | Cuatro soluciones `a_original` revisadas registraron cerca de 180 segundos; no existe resumen agregando todas las semillas ni un conjunto completo de resultados. | Baja-media | Falta resumen, configuración completa, iteraciones configuradas, estado final e inicialización. No se considera candidato descriptivo definitivo. |
| `output/experiments/20261216-010212/` | `low-36k-a-d-20261216-010212` | Resumen completo: perfil `low`, 10 semillas oficiales `[2027, 2031, 2037, 2041, 2053, 2063, 2069, 2081, 2087, 2099]`, 36000 iteraciones, configuraciones `a_original` y `d_calibrated_l10`, `complete=true`. Todas las ejecuciones revisadas llegan al límite de iteración. | `a`: promedio 36.36%, mínimo 26.84%, máximo 49.67%. `d`: promedio 36.70%, mínimo 27.13%, máximo 51.70%. Veredicto verdadero; mejor `d_calibrated_l10`. p base vs mejor 0.001953125; p a vs d 0.845703125. | Alta | Inicialización no registrada en el resumen. |
| `output/experiments/20261216-135440/` | `medium-500-a-20261216-135440` | Resumen completo: perfil `medium`, semilla `[2027]`, 500 iteraciones y solo `a_original`, `complete=true`. | Reducción 10.92%; veredicto verdadero; mejor `a_original`. Wilcoxon no calculable con una semilla. | Media-alta | Inicialización no registrada. El objetivo exacto no aparece en documentación ni archivo de metadatos. |
| `output/experiments/20261216-135659/` | `medium-36k-a-d-20261216-135659` | Resumen completo: perfil `medium`, semilla `[2027]`, 36000 iteraciones, configuraciones `a_original` y `d_calibrated_l10`, `complete=true`. | `a`: 17.57%; `d`: 14.63%; veredicto verdadero; mejor `a_original`. Wilcoxon no calculable con una semilla. | Media-alta | Inicialización no registrada. |
| `output/experiments/low/` | `PENDIENTE-CLASIFICACION-LOW-AGREGADO` | Es un layout histórico agregado sin timestamp. Tiene `experiment_summary.json`: perfil `low`, semillas `[2027, 2031, 2037, 2041, 2053]`, 36000 iteraciones y cuatro configuraciones `a/b/c/d`. Hay 5 `seed_summary.json`; las soluciones revisadas usan `stopped_by=time_limit`. | `a` 34.84%, `b` 32.93%, `c` 35.82%, `d` 39.33% de reducción promedio; veredicto verdadero; mejor `d`. p base vs mejor 0.0625; p a vs d 0.8125. | Media | No existe timestamp original ni `run_directory`; no se puede conservar una identificación temporal única sin inventarla. Inicialización no registrada. |
| `output/experiments/medium/` | `PENDIENTE-CLASIFICACION-MEDIUM-AGREGADO` | Layout histórico agregado. Solo contiene `medium/seed-2103/instance.json`; no hay resumen, seed_summary ni resultados SA. | Sin resultados experimentales verificables. | Muy baja | Falta objetivo, iteraciones, configuraciones, semillas adicionales, resumen y estado; no se puede clasificarse automáticamente. |

## Resumen de clasificación

- Ejecutables con evidencia suficiente para una propuesta descriptiva: 5: `213101`, `213233`, `010212`, `135440`, `135659`.
- Ejecutables parcialmente construidos y pendientes: 2: `213302`, `214330`.
- Layouts agregados históricos sin timestamp: 2: `low`, `medium`.
- Ningún directorio ha sido renombrado ni modificado en esta etapa.

## Estado de migración aprobado

Aprobada y aplicada el 2026-12-16.

- 5 directorios completos fueron renombrados exactamente según los nombres propuestos.
- `20261215-213302` y `20261215-214330` permanecieron intactos.
- `low/` y `medium/` permanecieron intactos.
- Se creó `MIGRACION_RENOMBRADO_EXPERIMENTOS.json` con rutas originales, rutas nuevas, fecha y capacidad reversible.
- Se creó `experiment_metadata.json` únicamente como archivo lateral de trazabilidad dentro de las nuevas rutas migradas.
- Los resultados, resúmenes y demás JSON originales no fueron editados.

## Pendiente de aprobación

No iniciaré la migración ni cambiaré archivos hasta que indiques explícitamente qué nombres aceptar, si deseas conservar nombres pendientes tal como están y si se permite crear metadatos laterales de trazabilidad solo después de la aprobación.
