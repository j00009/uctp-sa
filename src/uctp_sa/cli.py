from __future__ import annotations
import argparse
import json
import os
import signal
import sys
import time
from pathlib import Path
from pydantic import ValidationError
from .config import PROFILES, config_from_profile, GeneratorConfig, load_grid, DEFAULT_DAYS, DEFAULT_BLOCKS
from .generator import generate_instance
from .validation import validate_instance, validate_solution
from .verifier import verify_solution, build_student_report
from .baseline import BaselineFailure, build_greedy_baseline
from .sa import SAError, simulated_annealing_move
from .comparison import compare_reports
from .experiment import DEFAULT_SEEDS, run_experiment, run_profile_best, run_sensitivity
from .contracts import Instancia, Solucion, ReporteVerificador, ReporteEstudiantes, Bitacora, Comparacion, ResumenExperimento, EstadoProgreso
from .contracts.io import atomic_write_json, add_solution_identity, validate_solution_identity, read_document, validate_document, utc_now
from .traceability import build_bitacora

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="uctp-sa", description="Generador de instancias UCTP-SA")
    parser.add_argument("--json-errors", action="store_true", help="Emitir errores en stderr como JSON")
    sub = parser.add_subparsers(dest="command", required=True)
    gen = sub.add_parser("generate", help="Generar una instancia sintética")
    gen.add_argument("--profile", choices=["low", "medium", "high", "custom"], default="low")
    gen.add_argument("--sections", type=int)
    gen.add_argument("--students", type=int)
    gen.add_argument("--teachers", type=int)
    gen.add_argument("--rooms", type=int)
    gen.add_argument("--sessions-per-section", type=int, default=2)
    gen.add_argument("--days", type=int, default=5)
    gen.add_argument("--blocks-per-day", type=int, default=6)
    gen.add_argument("--grid", help="JSON con days y time_blocks")
    gen.add_argument("--seed", type=int, default=1001)
    gen.add_argument("--availability-ratio", type=float, default=0.85)
    gen.add_argument("--enrollments-min", type=int, default=2)
    gen.add_argument("--enrollments-max", type=int, default=5)
    gen.add_argument("--output", default="output/instance")

    verify = sub.add_parser("verify", help="Verificar una solución y calcular ventanas")
    verify.add_argument("--instance", required=True, help="Ruta a instance.json")
    verify.add_argument("--solution", required=True, help="Ruta al archivo de solución")
    verify.add_argument("--output", help="Ruta opcional para reporte JSON")

    baseline = sub.add_parser("baseline", help="Construir una línea base voraz independiente")
    baseline.add_argument("--instance", required=True, help="Ruta a instance.json")
    baseline.add_argument("--output", required=True, help="Ruta para baseline_solution.json")
    baseline.add_argument("--seed", type=int, default=None, help="Semilla reservada para desempates futuros")

    sa = sub.add_parser("sa", help="Optimizar con movimientos usando Simulated Annealing")
    sa.add_argument("--instance", required=True)
    sa.add_argument("--initial", help="Ruta explícita de solución inicial factible")
    sa.add_argument("--init", choices=["witness", "baseline"], default="baseline", help="Inicialización: testigo del generador o línea base")
    sa.add_argument("--output", required=True)
    sa.add_argument("--seed", type=int, default=101)
    sa.add_argument("--seconds", type=float, default=180.0)
    sa.add_argument("--iterations", type=int, default=36000, help="Máximo configurable de iteraciones; los segundos son un tope de seguridad")
    sa.add_argument("--curve-interval", type=int, default=200, help="Registrar costo y temperatura cada N iteraciones")
    sa.add_argument("--w", type=float, default=2.0)
    sa.add_argument("--p", type=float, default=3.0, help="Peso del exceso diario E")
    sa.add_argument("--move-move", type=int, default=55)
    sa.add_argument("--move-interchange", type=int, default=35)
    sa.add_argument("--move-room", type=int, default=10)
    sa.add_argument("--audit-every", type=int, default=0, help="Recalcular costo completo cada N iteraciones; 0 desactiva")
    sa.add_argument("--progress-file", help="Ruta para EstadoProgreso JSON")
    sa.add_argument("--progress-every", type=int, default=500)
    sa.add_argument("--cancel-file", help="Archivo de cancelación")
    sa.add_argument("--json-errors", action="store_true", help="Emitir errores en stderr como JSON")
    sa.add_argument("--k-per-session", type=int, default=None, help="Iteraciones totales por sesión")
    sa.add_argument("--level-length-sessions", type=int, default=None, help="Iteraciones por nivel como múltiplo de sesiones")
    sa.add_argument("--acceptance-target", type=float, default=None, help="Calibrar T0 para aceptar 0.20-0.30 de empeoramientos")
    sa.add_argument("--allow-infeasible", action="store_true", help="Permitir conflictos temporales con peso moderado")
    sa.add_argument("--hard-conflict-weight", type=float, default=50.0, help="Peso temporal de conflictos duros")

    compare = sub.add_parser("compare", help="Comparar ventanas de línea base y solución SA")
    compare.add_argument("--instance", required=True)
    compare.add_argument("--baseline", required=True)
    compare.add_argument("--optimized", required=True)
    compare.add_argument("--baseline-solution", help="Solución línea base opcional para verificar identidad")
    compare.add_argument("--optimized-solution", help="Solución optimizada opcional para verificar identidad")
    compare.add_argument("--output", required=True)
    compare.add_argument("--baseline-students", help="Reporte por estudiante de la línea base")
    compare.add_argument("--optimized-students", help="Reporte por estudiante de la solución optimizada")
    compare.add_argument("--w", type=float, default=2.0)
    compare.add_argument("--p", type=float, default=3.0)
    compare.add_argument("--tope-diario", type=int, default=4)

    experiment = sub.add_parser("experiment", help="Ejecutar experimento comparativo con tres configuraciones SA")
    experiment.add_argument("--profile", choices=["low", "medium", "high"], default="low")
    experiment.add_argument("--seeds", type=int, default=10, help="Cantidad de semillas oficiales/nuevas")
    experiment.add_argument("--iterations", type=int, default=36000)
    experiment.add_argument("--init", choices=["baseline", "witness"], default="baseline")
    experiment.add_argument("--medium-seeds", type=int, nargs="+", default=None)
    experiment.add_argument("--high-seeds", type=int, nargs="+", default=None)
    experiment.add_argument("--sensitivity", action="store_true", help="Repetir configuración c con T_final 0.05 y 0.20")
    experiment.add_argument("--workers", type=int, default=0, help="Procesos paralelos; 0 calcula automáticamente")
    experiment.add_argument("--cpu-fraction", type=float, default=0.8, help="Fracción automática de núcleos, entre 0.1 y 1.0")
    experiment.add_argument("--configs", default="a,b,c,d", help="Configuraciones separadas por coma: a,b,c,d")
    experiment.add_argument("--priority", choices=["normal", "high"], default="high", help="Prioridad de los procesos worker")
    experiment.add_argument("--name", default=None, help="Nombre personalizado opcional para el experimento")

    schema = sub.add_parser("schema", help="Exportar JSON Schemas de los contratos")
    schema_sub = schema.add_subparsers(dest="schema_command", required=True)
    schema_export = schema_sub.add_parser("export", help="Exportar todos los modelos")
    schema_export.add_argument("--out", default="schemas", help="Directorio de salida")

    return parser

def _write_progress(path: str | None, state: str, iteration: int, total: int, current: float, best: float, temperature: float, started: float) -> None:
    if not path:
        return
    progress = {
        "schema_version": "1.0",
        "generated_by": "uctp-sa",
        "created_at": utc_now(),
        "state": state,
        "iteration": iteration,
        "total_iteraciones": total,
        "costo_actual": float(current),
        "mejor_costo": float(best),
        "temperatura": float(temperature),
        "segundos_transcurridos": float(time.monotonic() - started),
        "updated_at": utc_now(),
    }
    validate_document(EstadoProgreso, progress, "progress")
    atomic_write_json(path, progress)

def _emit_error(args: argparse.Namespace, code: int, error_type: str, message: str, path: str | None = None) -> None:
    if getattr(args, "json_errors", False):
        payload = {"code": code, "error_type": error_type, "message": message, "path": path}
        sys.stderr.write(json.dumps(payload, ensure_ascii=False) + "\n")
    else:
        sys.stderr.write(str(message).rstrip() + "\n")

def _run() -> None:
    args = build_parser().parse_args()
    if args.command == "generate":
        if args.profile == "custom":
            required = ["sections", "students", "teachers", "rooms"]
            missing = [x for x in required if getattr(args, x) is None]
            if missing:
                raise SystemExit(f"Para --profile custom debes indicar: {', '.join('--' + x for x in missing)}")
            values = {
                "sections": args.sections, "students": args.students,
                "teachers": args.teachers, "rooms": args.rooms,
            }
        else:
            values = dict(PROFILES[args.profile])
            for name in ("sections", "students", "teachers", "rooms"):
                value = getattr(args, name)
                if value is not None:
                    values[name] = value

        if args.grid:
            days, blocks = load_grid(args.grid)
        else:
            if args.days > len(DEFAULT_DAYS):
                days = [f"DIA_{i+1}" for i in range(args.days)]
            else:
                days = DEFAULT_DAYS[:args.days]
            if args.blocks_per_day > len(DEFAULT_BLOCKS):
                blocks = [
                    {"id": f"B{i+1}", "start": f"{8+i:02d}:00", "end": f"{9+i:02d}:30"}
                    for i in range(args.blocks_per_day)
                ]
            else:
                blocks = DEFAULT_BLOCKS[:args.blocks_per_day]

        cfg = GeneratorConfig(
            **values,
            sessions_per_section=args.sessions_per_section,
            seed=args.seed,
            student_enrollments_min=args.enrollments_min,
            student_enrollments_max=args.enrollments_max,
            teacher_availability_ratio=args.availability_ratio,
            days=days,
            time_blocks=blocks,
        ).normalized()
        instance, solution = generate_instance(cfg)
        instance_errors = validate_instance(instance)
        solution_errors = validate_solution(instance, solution)
        if instance_errors or solution_errors:
            raise SystemExit("Error de validación:\n" + "\n".join(instance_errors + solution_errors))
        output = Path(args.output)
        output.mkdir(parents=True, exist_ok=True)
        validate_document(Instancia, instance, "instance")
        validate_document(Solucion, solution, "solution")
        atomic_write_json(output / "instance.json", instance)
        atomic_write_json(output / "reference_solution.json", solution)
        print(f"Instancia creada: {output / 'instance.json'}")
        print(f"Solución testigo: {output / 'reference_solution.json'}")
        print(f"Secciones: {len(instance['sections'])} | Estudiantes: {len(instance['students'])} | "
              f"Sesiones: {len(instance['sessions'])} | Inscripciones: {len(instance['enrollments'])}")
        print("Validación: OK (instancia y solución testigo factibles)")
    if args.command == "verify":
        instance = json.loads(Path(args.instance).read_text(encoding="utf-8"))
        solution = json.loads(Path(args.solution).read_text(encoding="utf-8"))
        validate_document(Instancia, instance, "instance")
        validate_document(Solucion, solution, "solution")
        mismatch = validate_solution_identity(instance, solution)
        if mismatch:
            raise SystemExit(2)
        report = verify_solution(instance, solution)
        student_report = build_student_report(instance, solution)
        validate_document(ReporteEstudiantes, student_report, "student_report")
        report_path = Path(args.output) if args.output else Path("report.json")
        atomic_write_json(report_path, report)
        student_path = report_path.with_name(report_path.stem + "_students.json")
        atomic_write_json(student_path, student_report)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        if not report["feasible"]:
            raise SystemExit(1)
        return
    if args.command == "baseline":
        instance = json.loads(Path(args.instance).read_text(encoding="utf-8"))
        validate_document(Instancia, instance, "instance")

        try:
            solution = build_greedy_baseline(instance, args.seed)
        except BaselineFailure as exc:
            raise SystemExit(str(exc))
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(output, solution)
        print(f"Línea base voraz creada: {output}")
        return
    if args.command == "sa":
        instance = json.loads(Path(args.instance).read_text(encoding="utf-8"))
        validate_document(Instancia, instance, "instance")

        if args.initial:
            initial_solution = json.loads(Path(args.initial).read_text(encoding="utf-8"))
            validate_document(Solucion, initial_solution, "solution")
            if validate_solution_identity(instance, initial_solution):
                raise SystemExit(2)
            init_name = "explicit"
        elif args.init == "witness":
            witness_path = Path(args.instance).with_name("reference_solution.json")
            if not witness_path.exists():
                raise SystemExit(2)
            initial_solution = json.loads(witness_path.read_text(encoding="utf-8"))
            validate_document(Solucion, initial_solution, "solution")
            init_name = "witness"
        else:
            initial_solution = build_greedy_baseline(instance, args.seed)
            init_name = "baseline"

        initial_report = verify_solution(instance, initial_solution)
        if not initial_report["feasible"]:
            _emit_error(args, 3, "infeasible_initial", "La solución inicial es infactible", args.initial)
            raise SystemExit(3)

        output = Path(args.output)
        started = time.monotonic()
        cancelled = {"value": False}

        def on_signal(signum, frame):
            cancelled["value"] = True

        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                signal.signal(sig, on_signal)
            except ValueError:
                pass

        def cancel_check():
            return cancelled["value"] or (bool(args.cancel_file) and Path(args.cancel_file).exists())

        def progress_callback(iteration, current, best, temperature):
            _write_progress(args.progress_file, "running", iteration, args.iterations, current, best, temperature, started)

        _write_progress(args.progress_file, "queued", 0, args.iterations, 0.0, 0.0, 100.0, started)
        _write_progress(args.progress_file, "running", 0, args.iterations, 0.0, 0.0, 100.0, started)

        try:
            best_solution = simulated_annealing_move(
                instance,
                initial_solution,
                seed=args.seed,
                max_iterations=args.iterations,
                maximum_seconds=args.seconds,
                curve_interval=args.curve_interval,
                w=args.w,
                p=args.p,
                move_move=args.move_move,
                move_interchange=args.move_interchange,
                move_room=args.move_room,
                audit_every=args.audit_every,
                cancel_check=cancel_check,
                progress_callback=progress_callback,
                progress_every=args.progress_every,
                iterations_per_session=args.k_per_session,
                level_length_sessions=args.level_length_sessions,
                acceptance_target=args.acceptance_target,
            )
        except (SAError, BaselineFailure) as exc:
            _write_progress(args.progress_file, "failed", 0, args.iterations, 0.0, 0.0, 100.0, started)
            _emit_error(args, 1, "unexpected", str(exc), args.output)
            raise SystemExit(1)

        best_solution["sa_metadata"]["initialization"] = init_name
        validate_document(Solucion, best_solution, "solution")
        final_report = verify_solution(instance, best_solution)
        if not final_report["feasible"]:
            _emit_error(args, 1, "invalid_solution", "La mejor solución no es factible", args.output)
            raise SystemExit(1)
        atomic_write_json(output, best_solution)

        effective_parameters = {
            "seed": args.seed,
            "iterations": args.iterations,
            "maximum_seconds": args.seconds,
            "temperature": 100.0,
            "final_temperature": 0.05,
            "w": args.w,
            "p": args.p,
            "tope_diario": 4,
            "curve_interval": args.curve_interval,
            "move_move": args.move_move,
            "move_interchange": args.move_interchange,
            "move_room": args.move_room,
            "audit_every": args.audit_every,
        }
        bitacora = build_bitacora(instance, args.seed, effective_parameters)
        bitacora_path = output.with_name("bitacora.json")
        validate_document(Bitacora, bitacora, "log")
        atomic_write_json(bitacora_path, bitacora)

        stopped_by = best_solution["sa_metadata"].get("stopped_by")
        if stopped_by == "cancelled":
            final_state = "cancelled"
        elif stopped_by == "time_limit":
            final_state = "finished"
        else:
            final_state = "finished"
        meta = best_solution["sa_metadata"]
        _write_progress(args.progress_file, final_state, meta["iterations"], args.iterations,
                        meta.get("cost_best", meta.get("cost_current_final", 0.0)), meta.get("cost_best", 0.0),
                        meta.get("temperature_final", 0.05), started)

        print(f"Mejor solución encontrada: {output}")
        if stopped_by == "cancelled":
            raise SystemExit(5)
        if stopped_by == "time_limit":
            raise SystemExit(4)
        return
    if args.command == "compare":
        instance = json.loads(Path(args.instance).read_text(encoding="utf-8"))
        baseline_report = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
        optimized_report = json.loads(Path(args.optimized).read_text(encoding="utf-8"))
        validate_document(Instancia, instance, "instance")
        validate_document(ReporteVerificador, baseline_report, "verifier_report")
        validate_document(ReporteVerificador, optimized_report, "verifier_report")
        for solution_path in (getattr(args, "baseline_solution", None), getattr(args, "optimized_solution", None)):
            if solution_path:
                solution = json.loads(Path(solution_path).read_text(encoding="utf-8"))
                validate_document(Solucion, solution, "solution")
                if validate_solution_identity(instance, solution):
                    raise SystemExit(2)
        baseline_students = None
        optimized_students = None
        if getattr(args, "baseline_students", None):
            baseline_students = json.loads(Path(args.baseline_students).read_text(encoding="utf-8"))
        elif getattr(args, "baseline_solution", None):
            baseline_solution = json.loads(Path(args.baseline_solution).read_text(encoding="utf-8"))
            baseline_students = build_student_report(instance, baseline_solution, args.tope_diario)
        if getattr(args, "optimized_students", None):
            optimized_students = json.loads(Path(args.optimized_students).read_text(encoding="utf-8"))
        elif getattr(args, "optimized_solution", None):
            optimized_solution = json.loads(Path(args.optimized_solution).read_text(encoding="utf-8"))
            optimized_students = build_student_report(instance, optimized_solution, args.tope_diario)
        if baseline_students:
            validate_document(ReporteEstudiantes, baseline_students, "student_report")
        if optimized_students:
            validate_document(ReporteEstudiantes, optimized_students, "student_report")
        report = compare_reports(
            instance, baseline_report, optimized_report,
            baseline_students=baseline_students,
            optimized_students=optimized_students,
            w=args.w, p=args.p, tope_diario=args.tope_diario,
        )
        validate_document(Comparacion, report, "comparison")
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(output, report)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return
    if args.command == "experiment":
        count = args.seeds
        if count < 1:
            raise SystemExit("--seeds debe ser al menos 1")
        selected_seeds = DEFAULT_SEEDS[:count]
        if count > len(DEFAULT_SEEDS):
            selected_seeds = DEFAULT_SEEDS
        print("Semillas oficiales:", ", ".join(str(seed) for seed in selected_seeds))
        summary = run_experiment(
            args.profile,
            selected_seeds,
            args.iterations,
            args.init,
            workers=args.workers,
            cpu_fraction=args.cpu_fraction,
            configs=args.configs,
            priority=args.priority,
            name=args.name,
        )

        print("\nSemilla | Base | Configuración | Ventanas | Red. | Conf. | Disc.")
        print("--------|------|---------------|----------|------|-------|------")
        for row in summary["rows"]:
            for name, config in row["configurations"].items():
                print(
                    f"{row['seed']} | {row['baseline_windows']} | {name} | "
                    f"{config['windows']} | {config['reduction_percent']:.2f}% | "
                    f"{config['hard_conflicts']} | {'sí' if config['discrepancy'] else 'no'}"
                )

        print("\nPromedio / mínimo / máximo de reducción:")
        for name, stats in summary["statistics"].items():
            print(f"{name}: {stats['average']:.2f}% / {stats['minimum']:.2f}% / {stats['maximum']:.2f}%")

        print("\nVeredicto 10%:", "CUMPLE" if summary["verdict_10_percent"] else "NO CUMPLE")
        print("Mejor configuración:", summary["best_configuration"])
        print("Línea base oficial por semilla:", summary["official_baseline_values"])
        print("Explicación:", summary["official_baseline_explanation"])
        if summary["diagnosis"]:
            print("Diagnóstico:", json.dumps(summary["diagnosis"], ensure_ascii=False))
        print("Resumen guardado en:", summary["run_directory"])
        if args.profile == "low" and args.medium_seeds:
            medium = run_profile_best("medium", args.medium_seeds, args.iterations)
            print("Perfil medio:", json.dumps(medium, ensure_ascii=False, indent=2))
        if args.profile == "low" and args.high_seeds:
            high = run_profile_best("high", args.high_seeds, args.iterations)
            print("Perfil alto:", json.dumps(high, ensure_ascii=False, indent=2))
        if args.profile == "low" and args.sensitivity:
            sensitivity = run_sensitivity("low", selected_seeds, args.iterations)
            print("Sensibilidad:", json.dumps(sensitivity, ensure_ascii=False, indent=2))
        print("Wilcoxon:", json.dumps(summary["wilcoxon"], ensure_ascii=False))
        if not summary.get("complete", True):
            print("Tareas fallidas:")
            for failure in summary.get("failed_tasks", []):
                print(
                    f"- semilla={failure['seed']} | config={failure['configuration']} | "
                    f"fase={failure['phase']} | error={failure['error']}"
                )
            raise SystemExit(1)
        return
    if args.command == "schema":
        if args.schema_command == "export":
            models = {
                "instancia": Instancia,
                "solucion": Solucion,
                "reporte_verificador": ReporteVerificador,
                "reporte_estudiantes": ReporteEstudiantes,
                "bitacora": Bitacora,
                "comparacion": Comparacion,
                "resumen_experimento": ResumenExperimento,
                "estado_progreso": EstadoProgreso,
            }
            out = Path(args.out)
            out.mkdir(parents=True, exist_ok=True)
            for name, model in models.items():
                atomic_write_json(out / f"{name}.schema.json", model.model_json_schema())
            print("Esquemas exportados:", ", ".join(str(out / f"{name}.schema.json") for name in models))
        return

def main() -> None:
    json_errors = "--json-errors" in sys.argv
    try:
        _run()
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 1
        if code not in (0, 4, 5):
            if json_errors:
                sys.stderr.write(json.dumps({
                    "code": code,
                    "error_type": "invalid_input" if code == 2 else "unexpected",
                    "message": str(exc.code) if exc.code is not None else "Error",
                    "path": None,
                }, ensure_ascii=False) + "\n")
        raise
    except ValidationError as exc:
        if json_errors:
            for error in exc.errors():
                sys.stderr.write(json.dumps({
                    "code": 2,
                    "error_type": "invalid_input",
                    "message": error["msg"],
                    "path": error["loc"][-1] if error["loc"] else None,
                }, ensure_ascii=False) + "\n")
        else:
            for error in exc.errors():
                sys.stderr.write(f"Error de validación en {error['loc'][-1] if error['loc'] else 'entrada'}: {error['msg']}\n")
        raise SystemExit(2)
    except (json.JSONDecodeError, ValueError) as exc:
        if json_errors:
            sys.stderr.write(json.dumps({"code": 2, "error_type": "invalid_input", "message": str(exc), "path": None}, ensure_ascii=False) + "\n")
        else:
            sys.stderr.write(str(exc) + "\n")
        raise SystemExit(2)
    except Exception as exc:
        if json_errors:
            sys.stderr.write(json.dumps({
                "code": 1,
                "error_type": "unexpected",
                "message": str(exc),
                "path": None,
            }, ensure_ascii=False) + "\n")
        else:
            sys.stderr.write(str(exc) + "\n")
        raise SystemExit(1)
