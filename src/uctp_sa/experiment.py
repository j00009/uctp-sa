from __future__ import annotations

import json
from pathlib import Path
from typing import Any
import os
import sys
import multiprocessing
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
import re
import subprocess
import time

from .baseline import build_greedy_baseline
from .config import config_from_profile
from .generator import generate_instance
from .sa import simulated_annealing_move
from .verifier import verify_solution
from .contracts.io import atomic_write_json


DEFAULT_SEEDS = [2027, 2031, 2037, 2041, 2053, 2063, 2069, 2081, 2087, 2099]


CONFIGURATIONS = {
    "a_original": {"temperature": 100.0, "calibrate_t0": False, "proportional_l_k": None},
    "b_calibrated": {"temperature": 100.0, "calibrate_t0": True, "proportional_l_k": None},
    "c_calibrated_l": {"temperature": 100.0, "calibrate_t0": True, "proportional_l_k": 50},
    "d_calibrated_l10": {"temperature": 100.0, "calibrate_t0": True, "proportional_l_k": 10},
}
CONFIG_ALIASES = {"a": "a_original", "b": "b_calibrated", "c": "c_calibrated_l", "d": "d_calibrated_l10"}


def normalize_experiment_name(value: str) -> str:
    normalized = re.sub(r"[^A-Za-z0-9]+", "-", value.strip()).strip("-").lower()
    return normalized[:80]


def format_iteration_count(iterations: int) -> str:
    if iterations > 0 and iterations % 1000 == 0:
        return f"{iterations // 1000}k"
    return str(iterations)


def generate_experiment_name(
    profile: str,
    iterations: int,
    init: str,
    configs: list[str] | str,
    timestamp: str,
    custom_name: str | None = None,
) -> str:
    timestamp = normalize_experiment_name(timestamp)
    if custom_name:
        stem = normalize_experiment_name(custom_name)
    else:
        if isinstance(configs, str):
            aliases = [x.strip() for x in configs.split(",") if x.strip()] or ["a", "b", "c", "d"]
        else:
            aliases = list(configs)
        normalized_aliases = []
        for alias in aliases:
            if alias in CONFIG_ALIASES:
                normalized_aliases.append(alias)
            elif alias in CONFIG_ALIASES.values():
                normalized_aliases.append(next(key for key, value in CONFIG_ALIASES.items() if value == alias))
        stem = "-".join([
            normalize_experiment_name(profile),
            format_iteration_count(iterations),
            normalize_experiment_name(init),
            "-".join(normalized_aliases) if normalized_aliases else "config",
        ])
    if not stem:
        stem = "experiment"
    return f"{stem}-{timestamp}"


def _git_commit() -> str | None:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None


def _project_version() -> str:
    try:
        from . import __version__
        return __version__
    except Exception:
        return "unknown"


def _write_experiment_metadata(run_root: Path, data: dict[str, Any]) -> None:
    atomic_write_json(run_root / "experiment_metadata.json", data)


def run_experiment(
    profile: str = "low",
    seeds: list[int] | None = None,
    iterations: int = 36000,
    init: str = "baseline",
    workers: int = 0,
    cpu_fraction: float = 0.8,
    configs: list[str] | str | None = None,
    priority: str = "high",
    base_dir: str | Path = Path("output") / "experiments",
    name: str | None = None,
) -> dict[str, Any]:
    effective_seeds = list(seeds or DEFAULT_SEEDS)
    if not effective_seeds:
        raise ValueError("Se necesita al menos una semilla")

    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    experiment_name = generate_experiment_name(profile, iterations, init, configs or ["a", "b", "c", "d"], timestamp, name)
    base = Path(base_dir)
    run_root = base / experiment_name
    collision_suffix = 1
    while run_root.exists():
        run_root = base / f"{experiment_name}-{collision_suffix:03d}"
        collision_suffix += 1

    started = time.time()
    run_root.mkdir(parents=True, exist_ok=False)
    experiment_id = run_root.name
    metadata = {
        "schema_version": "1.0",
        "experiment_id": experiment_id,
        "display_name": experiment_id,
        "profile": profile,
        "seeds": effective_seeds,
        "iterations": iterations,
        "initialization": init,
        "configurations": list(configs) if isinstance(configs, list) else (
            [x.strip() for x in (configs or "a,b,c,d").split(",") if x.strip()] 
            if isinstance(configs, str) else ["a", "b", "c", "d"]
        ),
        "workers": workers,
        "status": "running",
        "created_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "duration": None,
        "project_version": _project_version(),
        "git_commit": _git_commit(),
    }
    _write_experiment_metadata(run_root, metadata)

    try:
        summary = _run_experiment_impl(
            profile,
            effective_seeds,
            iterations,
            init,
            workers=workers,
            cpu_fraction=cpu_fraction,
            configs=configs,
            priority=priority,
            base_dir=base_dir,
            run_root=run_root,
        )
        metadata.update({
            "status": "completed" if summary.get("complete") else "failed",
            "workers": summary.get("workers", workers),
            "duration": round(time.time() - started, 3),
            "completed_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        })
        _write_experiment_metadata(run_root, metadata)
        return summary
    except Exception as exc:
        metadata.update({
            "status": "failed",
            "duration": round(time.time() - started, 3),
            "error": f"{type(exc).__name__}: {exc}",
            "completed_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        })
        _write_experiment_metadata(run_root, metadata)
        raise


def _run_experiment_impl(
    profile: str = "low",
    seeds: list[int] | None = None,
    iterations: int = 36000,
    init: str = "baseline",
    workers: int = 0,
    cpu_fraction: float = 0.8,
    configs: list[str] | str | None = None,
    priority: str = "high",
    base_dir: str | Path = Path("output") / "experiments",
    run_root: Path | None = None,
) -> dict[str, Any]:
    seeds = list(seeds or DEFAULT_SEEDS)
    if not seeds:
        raise ValueError("Se necesita al menos una semilla")
    if priority not in ("normal", "high"):
        raise ValueError("priority debe ser normal o high")

    if isinstance(configs, str):
        selected_aliases = [x.strip() for x in configs.split(",") if x.strip()] or ["a", "b", "c", "d"]
    elif configs:
        selected_aliases = list(configs)
    else:
        selected_aliases = ["a", "b", "c", "d"]

    unknown = [x for x in selected_aliases if x not in CONFIG_ALIASES]
    if unknown:
        raise ValueError("Configuraciones desconocidas: " + ", ".join(unknown))
    selected_names = []
    for alias in selected_aliases:
        name = CONFIG_ALIASES[alias]
        if name not in selected_names:
            selected_names.append(name)

    task_count = len(seeds) * len(selected_names)
    available_cpus = available_cpu_count()
    used_workers = calculate_workers(workers, cpu_fraction, task_count, available_cpus)
    percentage = (used_workers / available_cpus * 100.0) if available_cpus else 100.0
    print(
        f"workers usados={used_workers} | núcleos disponibles={available_cpus} | "
        f"porcentaje efectivo={percentage:.1f}% | tareas={task_count}",
        flush=True,
    )

    if run_root is None:
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        base = Path(base_dir)
        run_root = base / timestamp
        suffix = 1
        while run_root.exists():
            run_root = base / f"{timestamp}-{suffix:03d}"
            suffix += 1
    else:
        base = Path(base_dir)
    profile_root = run_root / profile
    profile_root.mkdir(parents=True, exist_ok=True)

    ctx = multiprocessing.get_context("spawn")

    seed_prepared: dict[int, dict[str, Any]] = {}
    failed_tasks: list[dict[str, Any]] = []
    with ProcessPoolExecutor(max_workers=used_workers, mp_context=ctx) as executor:
        seed_futures = {
            executor.submit(_prepare_seed_task, profile, seed, str(profile_root / f"seed-{seed}"), priority): seed
            for seed in seeds
        }
        for future in as_completed(seed_futures):
            seed = seed_futures[future]
            try:
                seed_prepared[seed] = future.result()
            except Exception as exc:
                error = f"{type(exc).__name__}: {exc}"
                for name in selected_names:
                    failed_tasks.append({"seed": seed, "configuration": name, "error": error, "phase": "seed"})

    interleaved_tasks: list[tuple[int, str]] = []
    for index in range(len(selected_names)):
        name = selected_names[index]
        for seed in seeds:
            if seed in seed_prepared:
                interleaved_tasks.append((seed, name))
    task_count = len(interleaved_tasks)
    results: dict[tuple[int, str], dict[str, Any]] = {}
    priority_warning: str | None = None
    completed = 0
    with ProcessPoolExecutor(max_workers=used_workers, mp_context=ctx) as executor:
        futures = {
            executor.submit(
                _run_config_task,
                profile,
                seed,
                name,
                init,
                iterations,
                str(profile_root / f"seed-{seed}"),
                priority,
            ): (seed, name)
            for seed, name in interleaved_tasks
        }
        for future in as_completed(futures):
            seed, name = futures[future]
            result = None
            try:
                result = future.result()
                results[(seed, name)] = result
                if result.get("priority_warning") and priority_warning is None:
                    priority_warning = result["priority_warning"]
            except Exception as exc:
                error = f"{type(exc).__name__}: {exc}"
                failed_tasks.append({"seed": seed, "configuration": name, "error": error, "phase": "config"})
            finally:
                completed += 1
                if result is not None:
                    print(
                        f"{completed}/{task_count} | semilla={seed} | config={name} | "
                        f"ventanas={result['windows']} | tiempo={result['seconds']:.3f}s",
                        flush=True,
                    )
                else:
                    print(f"{completed}/{task_count} | semilla={seed} | config={name} | FALLÓ", flush=True)

    if priority_warning:
        print("Aviso: no fue posible aplicar prioridad alta; el worker continuó con prioridad normal.", flush=True)

    rows: list[dict[str, Any]] = []
    for seed in seeds:
        seed_dir = profile_root / f"seed-{seed}"
        baseline_report_path = seed_dir / "baseline_report.json"
        if not baseline_report_path.exists():
            continue
        baseline_report = json.loads(baseline_report_path.read_text(encoding="utf-8"))
        row: dict[str, Any] = {
            "seed": seed,
            "baseline_windows": baseline_report["windows"]["total"],
            "configurations": {},
        }
        for name in selected_names:
            result = results.get((seed, name))
            if result is None:
                continue
            row["configurations"][name] = {
                "windows": result["windows"],
                "reduction_percent": result["reduction_percent"],
                "hard_conflicts": result["hard_conflicts"],
                "E": result["E"],
                "U": result["U"],
                "maximum_classes_per_day": result["maximum_classes_per_day"],
                "histogram": result["histogram"],
                "discrepancy": result["discrepancy"],
                "metadata": result["metadata"],
                "runtime": {
                    "seconds_elapsed": result["seconds"],
                    "iterations_per_second": (
                        result["metadata"]["iterations"] / result["seconds"]
                        if result["seconds"] > 0 else 0.0
                    ),
                    "pid": None,
                    "priority_applied": "process_pool",
                    "stopped_by": None,
                },
            }
        atomic_write_json(seed_dir / "seed_summary.json", row)
        rows.append(row)

    summary = _summarize(profile, seeds, iterations, rows, base_dir=profile_root.parent, configs=selected_names)
    summary["run_directory"] = str(run_root)
    summary["complete"] = not failed_tasks
    summary["workers"] = used_workers
    atomic_write_json(profile_root / "experiment_summary.json", summary)
    return summary


def _summarize(
    profile: str,
    seeds: list[int],
    iterations: int,
    rows: list[dict[str, Any]],
    base_dir: str | Path = Path("output") / "experiments",
    configs: list[str] | None = None,
) -> dict[str, Any]:
    names = configs or ["a_original", "b_calibrated", "c_calibrated_l", "d_calibrated_l10"]
    statistics: dict[str, Any] = {}

    for name in names:
        reductions = [row["configurations"][name]["reduction_percent"] for row in rows]
        statistics[name] = {
            "average": sum(reductions) / len(reductions) if reductions else 0.0,
            "minimum": min(reductions) if reductions else 0.0,
            "maximum": max(reductions) if reductions else 0.0,
        }

    available_names = [name for name in names if any(name in row["configurations"] for row in rows)]
    best_name = max(available_names, key=lambda name: statistics[name]["average"]) if available_names else None
    best = statistics[best_name] if best_name is not None else {"average": 0.0, "minimum": 0.0, "maximum": 0.0}
    verdict = best["average"] >= 10.0 and best["minimum"] >= 10.0

    overlap_values = []
    for seed in seeds:
        candidate_profile = Path(base_dir) / profile / f"seed-{seed}" / "instance.json"
        candidate_run = Path(base_dir) / f"seed-{seed}" / "instance.json"
        instance_path = candidate_profile if candidate_profile.exists() else candidate_run
        if not instance_path.exists():
            continue
        instance = json.loads(instance_path.read_text(encoding="utf-8"))
        enrollment_count = len(instance["enrollments"])
        student_count = len(instance["students"])
        overlap_values.append(enrollment_count / student_count if student_count else 0.0)

    overlap_average = sum(overlap_values) / len(overlap_values) if overlap_values else 0.0
    diagnosis = None
    if best["average"] < 10.0:
        final_acceptance = []
        best_updates = []
        for row in rows:
            meta = row["configurations"][best_name]["metadata"]
            counters = meta["counters"]
            proposed = counters["movements_proposed"]
            accepted = counters["accepted_improvements"] + counters["accepted_worse"] + counters["accepted_equal"]
            final_acceptance.append(accepted / proposed if proposed else 0.0)
            best_updates.append(counters["best_updates"])
        diagnosis = {
            "average_acceptance": sum(final_acceptance) / len(final_acceptance) if final_acceptance else 0.0,
            "average_best_updates": sum(best_updates) / len(best_updates) if best_updates else 0.0,
            "overlap_enrollments_per_student": overlap_average,
            "warning_high_overlap": overlap_average > 4.0,
        }

    baseline_values = [row["baseline_windows"] for row in rows]

    wilcoxon = {"baseline_vs_best": None, "a_vs_d": None}
    try:
        from scipy.stats import wilcoxon as scipy_wilcoxon
        paired = [row for row in rows if best_name is not None and best_name in row["configurations"]]
        baseline_windows = [row["baseline_windows"] for row in paired]
        best_windows = [row["configurations"][best_name]["windows"] for row in paired]
        if len(paired) >= 2:
            result = scipy_wilcoxon(baseline_windows, best_windows, alternative="two-sided")
            wilcoxon["baseline_vs_best"] = {"statistic": float(result.statistic), "p_value": float(result.pvalue)}

        if "a_original" in names and "d_calibrated_l10" in names:
            ad_paired = [
                row for row in rows
                if "a_original" in row["configurations"] and "d_calibrated_l10" in row["configurations"]
            ]
            if len(ad_paired) >= 2:
                a_windows = [row["configurations"]["a_original"]["windows"] for row in ad_paired]
                d_windows = [row["configurations"]["d_calibrated_l10"]["windows"] for row in ad_paired]
                result = scipy_wilcoxon(a_windows, d_windows, alternative="two-sided")
                wilcoxon["a_vs_d"] = {"statistic": float(result.statistic), "p_value": float(result.pvalue)}
    except Exception:
        wilcoxon = {"baseline_vs_best": None, "a_vs_d": None, "error": "scipy Wilcoxon unavailable"}

    return {
        "profile": profile,
        "seeds": seeds,
        "iterations": iterations,
        "official_baseline_explanation": (
            "La línea base depende de la semilla, los parámetros del generador y la versión del código; "
            "estas corridas usan una única construcción determinista por semilla y el valor oficial es baseline_windows."
        ),
        "official_baseline_values": baseline_values,
        "rows": rows,
        "statistics": statistics,
        "best_configuration": best_name,
        "verdict_10_percent": verdict,
        "seeds_below_10_percent": {
            name: [
                row["seed"] for row in rows
                if name in row["configurations"] and row["configurations"][name]["reduction_percent"] < 10.0
            ]
            for name in names
        },
        "diagnosis": diagnosis,
        "wilcoxon": wilcoxon,
    }


def run_profile_best(profile: str, seeds: list[int], iterations: int = 36000) -> dict[str, Any]:
    """Run the c-calibrated proportional-L configuration on a scaled profile."""
    root = Path("output") / "experiments" / profile
    rows: list[dict[str, Any]] = []
    for seed in seeds:
        seed_dir = root / f"seed-{seed}"
        seed_dir.mkdir(parents=True, exist_ok=True)
        instance, _witness = generate_instance(config_from_profile(profile, seed=seed))
        atomic_write_json(seed_dir / "instance.json", instance)
        baseline = build_greedy_baseline(instance, seed)
        atomic_write_json(seed_dir / "baseline_solution.json", baseline)
        baseline_report = verify_solution(instance, baseline)
        atomic_write_json(seed_dir / "baseline_report.json", baseline_report)

        config_dir = seed_dir / "best_c_calibrated_l"
        config_dir.mkdir(parents=True, exist_ok=True)
        solution = simulated_annealing_move(
            instance, baseline, seed=seed, temperature=100.0,
            max_iterations=iterations, maximum_seconds=3600.0,
            calibrate_t0=True, final_temperature=0.05,
            proportional_l_k=50, curve_interval=200,
        )
        atomic_write_json(config_dir / "solution.json", solution)
        report = verify_solution(instance, solution)
        atomic_write_json(config_dir / "report.json", report)

        baseline_windows = baseline_report["windows"]["total"]
        verified_windows = report["windows"]["total"]
        reduction = (baseline_windows - verified_windows) / baseline_windows * 100.0 if baseline_windows else 0.0
        meta = solution["sa_metadata"]
        seconds = meta.get("runtime", {}).get("seconds_elapsed", meta.get("seconds_elapsed", 0.0))
        rows.append({
            "seed": seed,
            "baseline_windows": baseline_windows,
            "windows": verified_windows,
            "reduction_percent": reduction,
            "hard_conflicts": report["hard_conflicts"],
            "E": report["daily_load"]["E"],
            "maximum_classes_per_day": report["daily_load"]["maximum_classes_per_student_day"],
            "seconds": seconds,
            "iterations_per_second": meta["iterations"] / seconds if seconds > 0 else 0.0,
        })

    result = {"profile": profile, "seeds": seeds, "iterations": iterations, "rows": rows}
    atomic_write_json(root / "scaled_profile_summary.json", result)
    return result


def run_sensitivity(profile: str, seeds: list[int], iterations: int = 36000) -> dict[str, Any]:
    """Repeat configuration c with T_final 0.05 and 0.20."""
    root = Path("output") / "experiments" / profile
    result: dict[str, Any] = {"profile": profile, "seeds": seeds, "iterations": iterations, "final_temperatures": {"0.05": [], "0.20": []}}
    for seed in seeds:
        seed_dir = root / f"seed-{seed}"
        instance = json.loads((seed_dir / "instance.json").read_text(encoding="utf-8"))
        baseline = json.loads((seed_dir / "baseline_solution.json").read_text(encoding="utf-8"))
        baseline_report = verify_solution(instance, baseline)
        for final_temperature in (0.05, 0.20):
            solution = simulated_annealing_move(
                instance, baseline, seed=seed, temperature=100.0,
                max_iterations=iterations, maximum_seconds=3600.0,
                calibrate_t0=True, final_temperature=final_temperature,
                proportional_l_k=50, curve_interval=200,
            )
            report = verify_solution(instance, solution)
            baseline_windows = baseline_report["windows"]["total"]
            verified_windows = report["windows"]["total"]
            reduction = (baseline_windows - verified_windows) / baseline_windows * 100.0 if baseline_windows else 0.0
            result["final_temperatures"][f"{final_temperature:.2f}"].append({
                "seed": seed,
                "windows": verified_windows,
                "reduction_percent": reduction,
                "hard_conflicts": report["hard_conflicts"],
            })

    atomic_write_json(root / "sensitivity_summary.json", result)
    return result


def available_cpu_count() -> int:
    try:
        return max(1, len(os.sched_getaffinity(0)))
    except AttributeError:
        return max(1, os.cpu_count() or 1)


def calculate_workers(workers: int = 0, cpu_fraction: float = 0.8, task_count: int = 1, available_cpus: int | None = None) -> int:
    if workers < 0:
        raise ValueError("--workers no puede ser negativo")
    if not 0.1 <= cpu_fraction <= 1.0:
        raise ValueError("--cpu-fraction debe estar entre 0.1 y 1.0")
    available = available_cpus if available_cpus is not None else available_cpu_count()
    available = max(1, available)
    used = max(1, int(cpu_fraction * available)) if workers == 0 else workers
    used = max(1, used)
    return min(task_count, used)


def _configure_worker_priority(priority: str) -> tuple[str, str | None]:
    if priority == "normal":
        return "normal", None
    if sys.platform.startswith("win"):
        try:
            import psutil
            psutil.Process().nice(psutil.ABOVE_NORMAL_PRIORITY_CLASS)
            return "above_normal", None
        except Exception as exc:
            return "normal", str(exc)
    try:
        os.nice(-5)
        return "high", None
    except (AttributeError, PermissionError, OSError) as exc:
        try:
            os.nice(0)
            return "normal", str(exc)
        except Exception:
            return "normal", str(exc)


def _prepare_worker(priority: str) -> tuple[str, str | None]:
    os.environ["OMP_NUM_THREADS"] = "1"
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    os.environ["MKL_NUM_THREADS"] = "1"
    return _configure_worker_priority(priority)


def _prepare_seed_task(profile: str, seed: int, seed_dir: str, priority: str = "normal") -> dict[str, Any]:
    _prepare_worker(priority)
    seed_path = Path(seed_dir)
    seed_path.mkdir(parents=True, exist_ok=True)
    instance, witness = generate_instance(config_from_profile(profile, seed=seed))
    atomic_write_json(seed_path / "instance.json", instance)
    atomic_write_json(seed_path / "reference_witness.json", witness)
    baseline = build_greedy_baseline(instance, seed)
    atomic_write_json(seed_path / "baseline_solution.json", baseline)
    baseline_report = verify_solution(instance, baseline)
    atomic_write_json(seed_path / "baseline_report.json", baseline_report)
    return {"seed": seed, "baseline_windows": baseline_report["windows"]["total"]}


def _run_config_task(profile: str, seed: int, name: str, init: str, iterations: int, run_seed_dir: str, priority: str) -> dict[str, Any]:
    applied_priority, priority_warning = _prepare_worker(priority)
    seed_dir = Path(run_seed_dir)
    instance = json.loads((seed_dir / "instance.json").read_text(encoding="utf-8"))
    baseline = json.loads((seed_dir / "baseline_solution.json").read_text(encoding="utf-8"))
    witness_path = seed_dir / "reference_witness.json"
    witness = json.loads(witness_path.read_text(encoding="utf-8")) if witness_path.exists() else None

    initial = baseline if init == "baseline" else witness
    if initial is None:
        raise RuntimeError("No existe solución testigo para inicialización witness")

    parameters = CONFIGURATIONS[name]
    solution = simulated_annealing_move(
        instance,
        initial,
        seed=seed,
        temperature=parameters["temperature"],
        max_iterations=iterations,
        maximum_seconds=3600.0,
        calibrate_t0=parameters["calibrate_t0"],
        final_temperature=0.05,
        proportional_l_k=parameters["proportional_l_k"],
        curve_interval=200,
    )

    meta = solution["sa_metadata"]
    seconds_elapsed = float(meta.pop("seconds_elapsed", 0.0))
    stopped_by = meta.pop("stopped_by", None)
    iterations_per_second = meta["iterations"] / seconds_elapsed if seconds_elapsed > 0 else 0.0
    meta.pop("runtime", None)

    config_dir = seed_dir / name
    config_dir.mkdir(parents=True, exist_ok=True)
    atomic_write_json(config_dir / "solution.json", solution)

    report = verify_solution(instance, solution)
    atomic_write_json(config_dir / "report.json", report)

    baseline_report = json.loads((seed_dir / "baseline_report.json").read_text(encoding="utf-8"))
    baseline_windows = baseline_report["windows"]["total"]
    verified_windows = report["windows"]["total"]
    return {
        "seed": seed,
        "name": name,
        "baseline_windows": baseline_windows,
        "windows": verified_windows,
        "reduction_percent": ((baseline_windows - verified_windows) / baseline_windows * 100.0) if baseline_windows else 0.0,
        "hard_conflicts": report["hard_conflicts"],
        "E": report["daily_load"]["E"],
        "U": report["daily_load"]["U"],
        "maximum_classes_per_day": report["daily_load"]["maximum_classes_per_student_day"],
        "histogram": report["daily_load"]["histogram_student_day"],
        "discrepancy": meta["windows_total"] != verified_windows,
        "metadata": meta,
        "seconds": seconds_elapsed,
        "priority_warning": priority_warning,
    }
