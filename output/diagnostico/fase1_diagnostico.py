import json
import time
from pathlib import Path

from uctp_sa.baseline import build_greedy_baseline
from uctp_sa.config import config_from_profile
from uctp_sa.generator import generate_instance
from uctp_sa.sa import simulated_annealing_move
from uctp_sa.verifier import verify_solution

ROOT = Path("output/diagnostico")
ROOT.mkdir(parents=True, exist_ok=True)

# Cortas corridas de perfil alto con la configuración efectiva actual.
high_instance, _ = generate_instance(config_from_profile("high", seed=2027))
high_baseline = build_greedy_baseline(high_instance, seed=2027)

configs = {
    "a_original": {"temperature": 100.0, "calibrate_t0": False, "proportional_l_k": None},
    "b_calibrated": {"temperature": 100.0, "calibrate_t0": True, "proportional_l_k": None},
    "c_calibrated_l": {"temperature": 100.0, "calibrate_t0": True, "proportional_l_k": 50},
    "d_calibrated_l10": {"temperature": 100.0, "calibrate_t0": True, "proportional_l_k": 10},
}

results = {}
for name, cfg in configs.items():
    started = time.monotonic()
    sol = simulated_annealing_move(
        high_instance,
        high_baseline,
        seed=2027,
        temperature=cfg["temperature"],
        max_iterations=2000,
        maximum_seconds=3600.0,
        calibrate_t0=cfg["calibrate_t0"],
        calibration_samples=500,
        final_temperature=0.05,
        proportional_l_k=cfg["proportional_l_k"],
        curve_interval=500,
    )
    elapsed = time.monotonic() - started
    report = verify_solution(high_instance, sol)
    meta = sol["sa_metadata"]
    levels = meta["level_acceptance"]
    worse = sum(row.get("accepted_worse", 0) for row in levels)
    rejected = sum(row.get("rejected_metropolis", 0) for row in levels)
    results[name] = {
        "t0_initial_metadata": meta["initial_temperature"],
        "alpha": meta["alpha"],
        "iterations_per_level": meta["iterations_per_level"],
        "levels_completed": len(levels),
        "temperature_final": meta["temperature_final"],
        "iterations": meta["iterations"],
        "windows": report["windows"]["total"],
        "hard_conflicts": report["hard_conflicts"],
        "seconds": elapsed,
        "iterations_per_second": meta["iterations"] / elapsed if elapsed else 0.0,
        "calibration": meta["calibration"],
        "level_acceptance": levels,
        "curve": meta["curve"],
    }

(ROOT / "fase1_perfil_alto_2000.json").write_text(
    json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
)

# Evidencia previa del perfil bajo: usa la curva ya guardada, sin ejecutar otra vez.
low_summary = Path("output/experiments/low-36k-a-d-20261216-010212/low/experiment_summary.json")
low = json.loads(low_summary.read_text(encoding="utf-8"))
row = next(r for r in low["rows"] if r["seed"] == 2027)
low_solution = Path("output/experiments/low-36k-a-d-20261216-010212/low/seed-2027/a_original/solution.json")
low_sol = json.loads(low_solution.read_text(encoding="utf-8"))
low_meta = low_sol["sa_metadata"]

low_points = {}
base_windows = row["baseline_windows"]
for target in (9000, 18000, 36000):
    available = [p for p in low_meta["curve"] if p["iteration"] <= target]
    point = available[-1] if available else low_meta["curve"][0]
    best_windows = point["best_windows"]
    low_points[str(target)] = {
        "iteration": point["iteration"],
        "best_windows": best_windows,
        "reduccion_porcentaje": ((base_windows - best_windows) / base_windows * 100.0) if base_windows else 0.0,
    }

(ROOT / "fase1_perfil_bajo_progresion.json").write_text(
    json.dumps({"base_windows": base_windows, "puntos": low_points}, ensure_ascii=False, indent=2),
    encoding="utf-8",
)

print(json.dumps({"high_2000": results, "low_progression": low_points}, ensure_ascii=False, indent=2))
