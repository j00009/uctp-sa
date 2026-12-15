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


def test_comparison_reports_load_metrics_and_overload_warning():
    instance = {"students": [{"id": "EST1"}]}
    baseline = {
        "feasible": True,
        "hard_conflicts": 0,
        "windows": {"total": 100, "daily_average_per_student": 20.0},
        "daily_load": {"E": 1, "U": 2, "maximum_classes_per_student_day": 5},
    }
    optimized = {
        "feasible": True,
        "hard_conflicts": 0,
        "windows": {"total": 80, "daily_average_per_student": 16.0},
        "daily_load": {"E": 3, "U": 1, "maximum_classes_per_student_day": 6},
    }

    report = compare_reports(instance, baseline, optimized)

    assert report["baseline"]["windows_total"] == 100
    assert report["baseline"]["U"] == 2
    assert report["baseline"]["E"] == 1
    assert report["baseline"]["maximum_classes_per_day"] == 5
    assert report["optimized"]["E"] == 3
    assert report["comparison"]["warning"] == "mejora con sobrecarga diaria"
