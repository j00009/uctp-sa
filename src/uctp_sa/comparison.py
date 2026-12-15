from __future__ import annotations

from typing import Any


def compare_reports(instance: dict[str, Any], baseline_report: dict[str, Any], optimized_report: dict[str, Any]) -> dict[str, Any]:
    baseline_windows = baseline_report["windows"]["total"]
    optimized_windows = optimized_report["windows"]["total"]
    baseline_load = baseline_report.get("daily_load", {})
    optimized_load = optimized_report.get("daily_load", {})
    if not baseline_load:
        baseline_load = {
            "E": baseline_report.get("E", 0),
            "U": baseline_report.get("U", 0),
            "maximum_classes_per_student_day": baseline_report.get("maximum_classes", 0),
        }
    if not optimized_load:
        optimized_load = {
            "E": optimized_report.get("E", 0),
            "U": optimized_report.get("U", 0),
            "maximum_classes_per_student_day": optimized_report.get("maximum_classes", 0),
        }

    student_count = len(instance["students"])

    reduction = baseline_windows - optimized_windows
    percentage = (reduction / baseline_windows * 100.0) if baseline_windows else 0.0

    return {
        "baseline": {
            "hard_conflicts": baseline_report["hard_conflicts"],
            "windows_total": baseline_windows,
            "daily_average_per_student": baseline_report["windows"].get("daily_average_per_student", 0.0),
            "U": baseline_report.get("U", baseline_load["U"]),
            "E": baseline_load["E"],
            "maximum_classes_per_day": baseline_load["maximum_classes_per_student_day"],
        },
        "optimized": {
            "hard_conflicts": optimized_report["hard_conflicts"],
            "windows_total": optimized_windows,
            "daily_average_per_student": optimized_report["windows"].get("daily_average_per_student", 0.0),
            "U": optimized_report.get("U", optimized_load["U"]),
            "E": optimized_load["E"],
            "maximum_classes_per_day": optimized_load["maximum_classes_per_student_day"],
        },
        "comparison": {
            "absolute_reduction": reduction,
            "percentage_reduction": percentage,
            "goal_at_least_10_percent": percentage >= 10.0,
            "all_solutions_feasible": baseline_report["feasible"] and optimized_report["feasible"],
            "students": student_count,
            "improvement_with_daily_overload": optimized_load["E"] > baseline_load["E"],
            "warning": (
                "mejora con sobrecarga diaria"
                if optimized_load["E"] > baseline_load["E"]
                else None
            ),
        },
    }
