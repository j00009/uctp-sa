import json

from uctp_sa.experiment import DEFAULT_SEEDS, _summarize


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
