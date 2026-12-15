from uctp_sa.comparison import compare_reports
from uctp_sa.verifier import build_student_report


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


def test_comparison_student_level_improve_worsen_equal():
    instance = {"students": [{"id": f"EST{i}"} for i in range(1, 11)]}
    baseline = {
        "feasible": True,
        "hard_conflicts": 0,
        "windows": {"total": 100, "daily_average_per_student": 20.0},
        "daily_load": {"E": 1, "U": 2, "maximum_classes_per_student_day": 5},
    }
    optimized = {
        "feasible": True,
        "hard_conflicts": 0,
        "windows": {"total": 90, "daily_average_per_student": 15.0},
        "daily_load": {"E": 2, "U": 1, "maximum_classes_per_student_day": 5},
    }

    report = compare_reports(instance, baseline, optimized)

    assert report["comparison"]["students_improved"] == 5
    assert report["comparison"]["students_worsened"] == 3
    assert report["comparison"]["students_equal"] == 2


def test_small_fixture_manual_student_window_counts():
    instance = {
        "students": [{"id": f"EST{i}"} for i in range(1, 11)],
    }
    baseline = {
        "feasible": True,
        "hard_conflicts": 0,
        "windows": {"total": 20, "daily_average_per_student": 2.0},
        "daily_load": {"E": 0, "U": 10, "maximum_classes_per_student_day": 2},
    }
    optimized = {
        "feasible": True,
        "hard_conflicts": 0,
        "windows": {"total": 17, "daily_average_per_student": 1.7},
        "daily_load": {"E": 0, "U": 8, "maximum_classes_per_student_day": 2},
    }
    baseline_students = {"estudiantes": [
        {"id": f"EST{i}", "ventanas_total": 2, "dias_con_una_clase": 1, "exceso_sobre_tope": 0}
        for i in range(1, 11)
    ]}
    optimized_students = {"estudiantes": [
        {"id": "EST1", "ventanas_total": 0, "dias_con_una_clase": 1, "exceso_sobre_tope": 0},
        {"id": "EST2", "ventanas_total": 3, "dias_con_una_clase": 1, "exceso_sobre_tope": 0},
        *[
            {"id": f"EST{i}", "ventanas_total": 2, "dias_con_una_clase": 1, "exceso_sobre_tope": 0}
            for i in range(3, 11)
        ],
    ]}

    report = compare_reports(
        instance, baseline, optimized,
        baseline_students=baseline_students,
        optimized_students=optimized_students,
        w=2.0, p=3.0, tope_diario=4,
    )
    windows = report["comparison"]["estudiantes"]["ventanas"]
    assert windows["mejoran"] == 1
    assert windows["empeoran"] == 1
    assert windows["iguales"] == 8
