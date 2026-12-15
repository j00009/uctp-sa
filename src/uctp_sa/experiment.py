from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .baseline import build_greedy_baseline
from .config import config_from_profile
from .generator import generate_instance
from .sa import simulated_annealing_move
from .verifier import verify_solution


DEFAULT_SEEDS = [2027, 2031, 2037, 2041, 2053]


def run_experiment(profile: str = "low", seeds: list[int] | None = None, iterations: int = 36000, init: str = "baseline") -> dict[str, Any]:
    seeds = seeds or DEFAULT_SEEDS
    root = Path("output") / "experiments" / profile
    rows: list[dict[str, Any]] = []

    for seed in seeds:
        seed_dir = root / f"seed-{seed}"
        seed_dir.mkdir(parents=True, exist_ok=True)

        instance, witness = generate_instance(config_from_profile(profile, seed=seed))
        (seed_dir / "instance.json").write_text(json.dumps(instance, ensure_ascii=False, indent=2), encoding="utf-8")

        baseline = build_greedy_baseline(instance, seed)
        (seed_dir / "baseline_solution.json").write_text(json.dumps(baseline, ensure_ascii=False, indent=2), encoding="utf-8")
        baseline_report = verify_solution(instance, baseline)
        (seed_dir / "baseline_report.json").write_text(json.dumps(baseline_report, ensure_ascii=False, indent=2), encoding="utf-8")
        baseline_windows = baseline_report["windows"]["total"]

        row: dict[str, Any] = {
            "seed": seed,
            "baseline_windows": baseline_windows,
            "configurations": {},
        }

        configurations = {
            "a_original": {
                "temperature": 100.0,
                "calibrate_t0": False,
                "proportional_l_k": None,
            },
            "b_calibrated": {
                "temperature": 100.0,
                "calibrate_t0": True,
                "proportional_l_k": None,
            },
            "c_calibrated_l": {
                "temperature": 100.0,
                "calibrate_t0": True,
                "proportional_l_k": 50,
            },
        }

        for name, parameters in configurations.items():
            config_dir = seed_dir / name
            config_dir.mkdir(parents=True, exist_ok=True)

            initial_solution = baseline if init == "baseline" else witness

            solution = simulated_annealing_move(
                instance,
                initial_solution,
                seed=seed,
                temperature=parameters["temperature"],
                max_iterations=iterations,
                maximum_seconds=180.0,
                calibrate_t0=parameters["calibrate_t0"],
                final_temperature=0.05,
                proportional_l_k=parameters["proportional_l_k"],
                curve_interval=200,
            )
            solution_path = config_dir / "solution.json"
            solution_path.write_text(json.dumps(solution, ensure_ascii=False, indent=2), encoding="utf-8")

            report = verify_solution(instance, solution)
            (config_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

            verified_windows = report["windows"]["total"]
            internal_windows = solution["sa_metadata"]["windows_total"]
            discrepancy = internal_windows != verified_windows
            reduction = (
                (baseline_windows - verified_windows) / baseline_windows * 100.0
                if baseline_windows
                else 0.0
            )

            row["configurations"][name] = {
                "windows": verified_windows,
                "reduction_percent": reduction,
                "hard_conflicts": report["hard_conflicts"],
                "discrepancy": discrepancy,
                "metadata": solution["sa_metadata"],
            }

        (seed_dir / "seed_summary.json").write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding="utf-8")
        rows.append(row)

    summary = _summarize(profile, seeds, iterations, rows)
    (root / "experiment_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def _summarize(profile: str, seeds: list[int], iterations: int, rows: list[dict[str, Any]]) -> dict[str, Any]:
    names = ["a_original", "b_calibrated", "c_calibrated_l"]
    statistics: dict[str, Any] = {}

    for name in names:
        reductions = [row["configurations"][name]["reduction_percent"] for row in rows]
        statistics[name] = {
            "average": sum(reductions) / len(reductions) if reductions else 0.0,
            "minimum": min(reductions) if reductions else 0.0,
            "maximum": max(reductions) if reductions else 0.0,
        }

    best_name = max(names, key=lambda name: statistics[name]["average"])
    best = statistics[best_name]
    verdict = best["average"] >= 10.0 and best["minimum"] >= 10.0

    overlap_values = []
    for seed in seeds:
        instance_path = Path("output") / "experiments" / profile / f"seed-{seed}" / "instance.json"
        instance = json.loads(instance_path.read_text(encoding="utf-8"))
        enrollment_count = len(instance["enrollments"])
        student_count = len(instance["students"])
        section_count = len(instance["sections"])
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
            name: [row["seed"] for row in rows if row["configurations"][name]["reduction_percent"] < 10.0]
            for name in names
        },
        "diagnosis": diagnosis,
    }
