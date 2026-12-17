import json
import time
from pathlib import Path

from uctp_sa.baseline import build_greedy_baseline
from uctp_sa.config import config_from_profile
from uctp_sa.generator import generate_instance
from uctp_sa.sa import simulated_annealing_move
from uctp_sa.verifier import verify_solution

instance, _ = generate_instance(config_from_profile("high", seed=2027))
baseline = build_greedy_baseline(instance, seed=2027)
baseline_report = verify_solution(instance, baseline)
started = time.monotonic()
solution = simulated_annealing_move(
    instance, baseline, seed=2027,
    temperature=100.0,
    max_iterations=2000,
    maximum_seconds=600.0,
    acceptance_target=0.25,
    calibration_samples=2000,
    allow_infeasible=True,
    hard_conflict_weight=50.0,
    audit_every=500,
)
elapsed = time.monotonic() - started
report = verify_solution(instance, solution)
meta = solution["sa_metadata"]
result = {
    "profile": "high",
    "seed": 2027,
    "iterations": meta["iterations"],
    "seconds": elapsed,
    "iterations_per_second": meta["iterations"] / elapsed if elapsed else 0.0,
    "baseline_windows": baseline_report["windows"]["total"],
    "windows": report["windows"]["total"],
    "reduction_percent": (baseline_report["windows"]["total"] - report["windows"]["total"]) / baseline_report["windows"]["total"] * 100.0,
    "hard_conflicts": report["hard_conflicts"],
    "discrepancy": meta["max_cost_discrepancy"],
    "time_capped": meta["time_capped"],
    "calibration": meta["calibration"],
}
Path("output/diagnostico/fase_d.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(result, ensure_ascii=False, indent=2))
