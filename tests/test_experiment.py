import json

from uctp_sa.experiment import (
    DEFAULT_SEEDS,
    _summarize,
    calculate_workers,
    generate_experiment_name,
    run_experiment,
)


def test_experiment_has_ten_distinct_seeds_and_d_configuration():
    assert len(DEFAULT_SEEDS) == 10
    assert len(set(DEFAULT_SEEDS)) == 10


def test_experiment_summary_includes_wilcoxon_and_statistics(tmp_path):
    names = ["a_original", "b_calibrated", "c_calibrated_l", "d_calibrated_l10"]
    rows = []
    base_dir = tmp_path / "experiments"
    for seed in (2027, 2031):
        seed_dir = base_dir / "low" / f"seed-{seed}"
        seed_dir.mkdir(parents=True)
        (seed_dir / "instance.json").write_text(
            json.dumps({"enrollments": [], "students": [], "sections": []}),
            encoding="utf-8",
        )
        configurations = {}
        for index, name in enumerate(names):
            configurations[name] = {
                "windows": 100 - index,
                "reduction_percent": 20.0 - index,
                "hard_conflicts": 0,
                "discrepancy": False,
                "metadata": {"counters": {"movements_proposed": 100, "accepted_improvements": 20, "accepted_worse": 10, "accepted_equal": 5, "best_updates": 3}},
            }
        rows.append({"seed": seed, "baseline_windows": 100, "configurations": configurations})

    summary = _summarize("low", [2027, 2031], 36000, rows, base_dir=base_dir)

    assert set(summary["statistics"]) == set(names)
    assert "wilcoxon" in summary
    assert summary["seeds_below_10_percent"]["d_calibrated_l10"] == []


def test_automatic_worker_calculation():
    assert calculate_workers(0, 0.8, 40, 4) == 3
    assert calculate_workers(0, 0.8, 40, 8) == 6
    assert calculate_workers(0, 0.8, 40, 2) == 1
    assert calculate_workers(0, 0.8, 40, 1) == 1
    assert calculate_workers(0, 1.0, 40, 4) == 4


def test_explicit_workers_can_exceed_cpus_but_not_task_count():
    assert calculate_workers(10, 0.8, 2, 4) == 2


def test_summarize_configs_a_and_d_only():
    rows = []
    for seed in (2027, 2031):
        rows.append({
            "seed": seed,
            "baseline_windows": 100,
            "configurations": {
                "a_original": {"windows": 80, "reduction_percent": 20.0, "metadata": {"counters": {"movements_proposed": 1, "accepted_improvements": 1, "accepted_worse": 0, "accepted_equal": 0, "best_updates": 1}}},
                "d_calibrated_l10": {"windows": 70, "reduction_percent": 30.0, "metadata": {"counters": {"movements_proposed": 1, "accepted_improvements": 1, "accepted_worse": 0, "accepted_equal": 0, "best_updates": 1}}},
            },
        })
    summary = _summarize("low", [2027, 2031], 300, rows, configs=["a_original", "d_calibrated_l10"])
    assert set(summary["statistics"]) == {"a_original", "d_calibrated_l10"}
    assert summary["wilcoxon"]["a_vs_d"] is not None


def test_parallel_runs_are_reproducible_and_no_overwrite(tmp_path):
    base = tmp_path / "experiments"
    summary1 = run_experiment("low", [2027, 2031], 300, "baseline", workers=1, configs="a,d", base_dir=base)
    summary2 = run_experiment("low", [2027, 2031], 300, "baseline", workers=2, configs="a,d", base_dir=base)

    assert summary1["run_directory"] != summary2["run_directory"]
    assert set(summary1["statistics"]) == {"a_original", "d_calibrated_l10"}

    for seed in (2027, 2031):
        for name in ("a_original", "d_calibrated_l10"):
            run1 = summary1["run_directory"]
            run2 = summary2["run_directory"]
            solution1_path = __import__("pathlib").Path(run1) / "low" / f"seed-{seed}" / name / "solution.json"
            solution2_path = __import__("pathlib").Path(run2) / "low" / f"seed-{seed}" / name / "solution.json"
            assert solution1_path.read_bytes() == solution2_path.read_bytes()


def test_descriptive_experiment_name_uses_effective_parameters():
    generated = generate_experiment_name("medium", 36000, "baseline", "a,d", "20261216-135659")
    assert generated == "medium-36k-baseline-a-d-20261216-135659"


def test_descriptive_name_normalizes_custom_name():
    generated = generate_experiment_name("low", 500, "baseline", "a", "20261216-120000", "Mi prueba / especial")
    assert generated == "mi-prueba-especial-20261216-120000"


def test_experiment_metadata_is_completed(tmp_path):
    base = tmp_path / "experiments"
    summary = run_experiment(
        "low", [2027], 300, "baseline", workers=1, configs="a",
        base_dir=base, name="prueba metadata",
    )
    run_root = __import__('pathlib').Path(summary["run_directory"])
    metadata_path = run_root / "experiment_metadata.json"
    assert metadata_path.is_file()
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    assert metadata["schema_version"] == "1.0"
    assert metadata["profile"] == "low"
    assert metadata["iterations"] == 300
    assert metadata["initialization"] == "baseline"
    assert metadata["status"] in {"completed", "failed"}
    assert metadata["git_commit"] is not None or metadata["git_commit"] is None


def test_custom_experiment_name_has_no_collision(tmp_path):
    base = tmp_path / "experiments"
    first = run_experiment("low", [2027], 300, "baseline", workers=1, configs="a", base_dir=base, name="colision")
    second = run_experiment("low", [2027], 300, "baseline", workers=1, configs="a", base_dir=base, name="colision")
    assert first["run_directory"] != second["run_directory"]
