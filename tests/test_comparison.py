from uctp_sa.comparison import compare_reports


def test_comparison_calculates_percentage_reduction():
    instance = {"students": [{"id": "EST1"}]}
    baseline = {
        "feasible": True,
        "hard_conflicts": 0,
        "windows": {"total": 100, "daily_average_per_student": 20.0},
    }
    optimized = {
        "feasible": True,
        "hard_conflicts": 0,
        "windows": {"total": 80, "daily_average_per_student": 16.0},
    }

    report = compare_reports(instance, baseline, optimized)

    assert report["comparison"]["absolute_reduction"] == 20
    assert report["comparison"]["percentage_reduction"] == 20.0
    assert report["comparison"]["goal_at_least_10_percent"] is True
