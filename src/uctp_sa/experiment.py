from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .baseline import build_greedy_baseline
from .config import config_from_profile
from .generator import generate_instance
from .sa import simulated_annealing_move
from .verifier import verify_solution


DEFAULT_SEEDS = [2027, 2031, 2037, 2041, 2053, 2063, 2069, 2081, 2087, 2099]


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
            "d_calibrated_l10": {
                "temperature": 100.0,
                "calibrate_t0": True,
                "proportional_l_k": 10,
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

            meta = solution["sa_metadata"]
            seconds = meta.get("runtime", {}).get("seconds_elapsed", meta.get("seconds_elapsed", 0.0))
            iterations_per_second = meta["iterations"] / seconds if seconds > 0 else 0.0
            row["configurations"][name] = {
                "windows": verified_windows,
                "reduction_percent": reduction,
                "hard_conflicts": report["hard_conflicts"],
                "E": report["daily_load"]["E"],
                "U": report["daily_load"]["U"],
                "maximum_classes_per_day": report["daily_load"]["maximum_classes_per_student_day"],
                "histogram": report["daily_load"]["histogram_student_day"],
                "seconds": seconds,
                "iterations_per_second": iterations_per_second,
                "discrepancy": discrepancy,
                "metadata": meta,
            }

        (seed_dir / "seed_summary.json").write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding="utf-8")
        rows.append(row)

    summary = _summarize(profile, seeds, iterations, rows, base_dir=root.parent)
    (root / "experiment_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def _summarize(
    profile: str,
    seeds: list[int],
    iterations: int,
    rows: list[dict[str, Any]],
    base_dir: str | Path = Path("output") / "experiments",
) -> dict[str, Any]:
    names = ["a_original", "b_calibrated", "c_calibrated_l", "d_calibrated_l10"]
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
        instance_path = Path(base_dir) / profile / f"seed-{seed}" / "instance.json"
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

    wilcoxon = {"baseline_vs_best": None, "a_vs_d": None}
    try:
        from scipy.stats import wilcoxon as scipy_wilcoxon
        baseline_windows = [row["baseline_windows"] for row in rows]
        best_windows = [row["configurations"][best_name]["windows"] for row in rows]
        if len(rows) >= 2:
            result = scipy_wilcoxon(baseline_windows, best_windows, alternative="two-sided")
            wilcoxon["baseline_vs_best"] = {"statistic": float(result.statistic), "p_value": float(result.pvalue)}

            a_windows = [row["configurations"]["a_original"]["windows"] for row in rows]
            d_windows = [row["configurations"]["d_calibrated_l10"]["windows"] for row in rows]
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
            name: [row["seed"] for row in rows if row["configurations"][name]["reduction_percent"] < 10.0]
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
        (seed_dir / "instance.json").write_text(json.dumps(instance, ensure_ascii=False, indent=2), encoding="utf-8")
        baseline = build_greedy_baseline(instance, seed)
        (seed_dir / "baseline_solution.json").write_text(json.dumps(baseline, ensure_ascii=False, indent=2), encoding="utf-8")
        baseline_report = verify_solution(instance, baseline)
        (seed_dir / "baseline_report.json").write_text(json.dumps(baseline_report, ensure_ascii=False, indent=2), encoding="utf-8")

        config_dir = seed_dir / "best_c_calibrated_l"
        config_dir.mkdir(parents=True, exist_ok=True)
        solution = simulated_annealing_move(
            instance, baseline, seed=seed, temperature=100.0,
            max_iterations=iterations, maximum_seconds=180.0,
            calibrate_t0=True, final_temperature=0.05,
            proportional_l_k=50, curve_interval=200,
        )
        (config_dir / "solution.json").write_text(json.dumps(solution, ensure_ascii=False, indent=2), encoding="utf-8")
        report = verify_solution(instance, solution)
        (config_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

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
    (root / "scaled_profile_summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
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
                max_iterations=iterations, maximum_seconds=180.0,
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

    (root / "sensitivity_summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result
