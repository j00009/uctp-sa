import time
from uctp_sa.config import config_from_profile
from uctp_sa.generator import generate_instance
from uctp_sa.baseline import build_greedy_baseline
from uctp_sa.sa import simulated_annealing_move

instance, _ = generate_instance(config_from_profile("high", seed=2027))
baseline = build_greedy_baseline(instance, seed=2027)
started = time.monotonic()
solution = simulated_annealing_move(instance, baseline, seed=2027, temperature=100.0, max_iterations=500, maximum_seconds=3600.0)
elapsed = time.monotonic() - started
print({"elapsed": elapsed, "iterations_per_second": 500 / elapsed, "iterations": solution["sa_metadata"]["iterations"], "windows": solution["sa_metadata"]["windows_total"]})
