from __future__ import annotations

from collections import defaultdict
from typing import Any

from .domain import ContractError, parse_instance, parse_solution
from .config import optimization_config
from .contracts.io import utc_now


REPORT_VERSION = "1.0"


def verify_solution(instance: dict[str, Any], solution: dict[str, Any], tope_diario: int | None = None) -> dict[str, Any]:
    """Recompute hard conflicts and window metrics without using SA or cost code."""
    conflicts: dict[str, int] = {
        "missing_sessions": 0,
        "duplicate_sessions": 0,
        "unknown_sessions": 0,
        "student_conflicts": 0,
        "teacher_conflicts": 0,
        "room_conflicts": 0,
        "room_capacity": 0,
        "teacher_availability": 0,
        "section_wrong_identity": 0,
        "section_days_distinct": 0,
    }

    issues: list[str] = []
    try:
        parse_instance(instance)
        parsed_assignments = parse_solution(solution)
    except ContractError as exc:
        return {
            "schema_version": "1.0",
            "generated_by": "uctp-sa",
            "created_at": utc_now(),
            "report_version": REPORT_VERSION,
            "feasible": False,
            "hard_conflicts": sum(conflicts.values()),
            "conflicts": conflicts,
            "windows": {"total": 0, "daily_average_per_student": 0.0, "students_below_or_equal_one_day": 0},
            "issues": [str(exc)],
            "E": 0,
            "U": 0,
            "maximum_classes": 0,
            "histogram": {"0": 0, "1": 0, "2": 0, "3": 0, "4": 0, "5+": 0},
            "daily_load": {
                "tope_diario": tope_diario if tope_diario is not None else 4,
                "E": 0,
                "U": 0,
                "maximum_classes_per_student_day": 0,
                "maximum_classes_global": 0,
                "maximum_classes_by_student": {},
                "histogram_student_day": {"0": 0, "1": 0, "2": 0, "3": 0, "4": 0, "5+": 0},
            },
        }

    sessions = {s["id"]: s for s in instance["sessions"]}
    sections = {s["id"]: s for s in instance["sections"]}
    rooms = {r["id"]: r for r in instance["rooms"]}
    days = instance["grid"]["days"]
    block_ids = [b["id"] for b in instance["grid"]["time_blocks"]]
    availability = {
        (x["teacher_id"], x["day"], x["block_id"])
        for x in instance["teacher_availability"]
    }

    enrollments: dict[str, list[str]] = defaultdict(list)
    for enrollment in instance["enrollments"]:
        enrollments[enrollment["section_id"]].append(enrollment["student_id"])

    seen_sessions: set[str] = set()
    teacher_slots: set[tuple[str, str, str]] = set()
    room_slots: set[tuple[str, str, str]] = set()
    student_slots: set[tuple[str, str, str]] = set()
    section_days: dict[str, set[str]] = defaultdict(set)

    for assignment in parsed_assignments:
        session_id = assignment.session_id
        if session_id not in sessions:
            conflicts["unknown_sessions"] += 1
            issues.append(f"Sesión desconocida: {session_id}")
            continue
        if session_id in seen_sessions:
            conflicts["duplicate_sessions"] += 1
            issues.append(f"Sesión duplicada: {session_id}")
        seen_sessions.add(session_id)

        session = sessions[session_id]
        section_id = session["section_id"]
        section = sections[section_id]
        teacher_id = section["teacher_id"]

        if assignment.section_id != section_id or assignment.teacher_id != teacher_id:
            conflicts["section_wrong_identity"] += 1
            issues.append(f"Identidad incorrecta en asignación de {session_id}")

        if assignment.day not in days or assignment.block_id not in block_ids:
            issues.append(f"Bloque fuera de grilla en asignación de {session_id}")
            continue

        slot = (assignment.day, assignment.block_id)
        if (teacher_id, *slot) not in availability:
            conflicts["teacher_availability"] += 1
            issues.append(f"Docente no disponible: {session_id}")

        teacher_key = (teacher_id, assignment.day, assignment.block_id)
        if teacher_key in teacher_slots:
            conflicts["teacher_conflicts"] += 1
            issues.append(f"Choque de docente en {assignment.day}/{assignment.block_id}")
        teacher_slots.add(teacher_key)

        if assignment.room_id not in rooms:
            issues.append(f"Sala inexistente: {assignment.room_id}")
            continue

        room_key = (assignment.room_id, assignment.day, assignment.block_id)
        if room_key in room_slots:
            conflicts["room_conflicts"] += 1
            issues.append(f"Choque de sala en {assignment.day}/{assignment.block_id}")
        room_slots.add(room_key)

        enrolled_count = len(enrollments[section_id])
        if rooms[assignment.room_id]["capacity"] < enrolled_count:
            conflicts["room_capacity"] += 1
            issues.append(f"Aforo insuficiente para {session_id}")

        section_days[section_id].add(assignment.day)
        for student_id in enrollments[section_id]:
            student_key = (student_id, assignment.day, assignment.block_id)
            if student_key in student_slots:
                conflicts["student_conflicts"] += 1
                issues.append(f"Choque de estudiante {student_id} en {assignment.day}/{assignment.block_id}")
            student_slots.add(student_key)

    missing = set(sessions) - seen_sessions
    conflicts["missing_sessions"] = len(missing)
    for session_id in sorted(missing):
        issues.append(f"Sesión ausente: {session_id}")

    for section_id, section in sections.items():
        expected_sessions = [s for s in sessions.values() if s["section_id"] == section_id]
        if len(section_days[section_id]) != len(expected_sessions):
            conflicts["section_days_distinct"] += 1
            issues.append(f"Sesiones de {section_id} no están en días distintos")

    windows_by_student: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    block_order = {block_id: index for index, block_id in enumerate(block_ids)}
    for student_id in instance["students"]:
        student_id = student_id["id"]
        for day in days:
            windows_by_student[student_id][day]

    for section_id, student_ids in enrollments.items():
        for assignment in parsed_assignments:
            if assignment.section_id != section_id:
                continue
            for student_id in student_ids:
                windows_by_student[student_id][assignment.day].add(assignment.block_id)

    total_windows = 0
    students_with_less_than_or_equal_one_day = 0
    for student_id in windows_by_student:
        one_block_days = 0
        for day in days:
            occupied = windows_by_student[student_id][day]
            if not occupied:
                continue
            ordered = sorted(occupied, key=block_order.get)
            indices = [block_order[block_id] for block_id in ordered]
            gaps = len(set(block_ids) - occupied) if False else 0
            if len(indices) > 1:
                gaps = sum(
                    1
                    for block_index in range(min(indices), max(indices) + 1)
                    if block_index in range(len(block_ids))
                    and block_ids[block_index] not in occupied
                )
            else:
                one_block_days += 1
            total_windows += gaps
        if one_block_days >= 1:
            students_with_less_than_or_equal_one_day += 1

    student_count = len(instance["students"])
    daily_average = total_windows / (student_count * len(days)) if student_count and days else 0.0
    hard_conflicts = sum(conflicts.values())

    optimization = optimization_config()
    if tope_diario is not None:
        optimization = optimization_config({"tope_diario": tope_diario})

    student_day_classes: dict[str, dict[str, set[str]]] = {
        student["id"]: {day: set() for day in days}
        for student in instance["students"]
    }
    for section_id, student_ids in enrollments.items():
        for assignment in parsed_assignments:
            if assignment.section_id != section_id:
                continue
            for student_id in student_ids:
                student_day_classes[student_id][assignment.day].add(assignment.block_id)

    E = 0
    U = 0
    maximum_classes = 0
    histogram = {str(count): 0 for count in range(5)}
    histogram["5+"] = 0
    for student_id in sorted(student_day_classes):
        for day in days:
            count = len(student_day_classes[student_id][day])
            maximum_classes = max(maximum_classes, count)
            if count == 1:
                U += 1
            if count > optimization.tope_diario:
                E += count - optimization.tope_diario
            if count <= 4:
                histogram[str(count)] += 1
            else:
                histogram["5+"] += 1

    maximum_by_student = {
        student_id: max(len(student_day_classes[student_id][day]) for day in days)
        for student_id in sorted(student_day_classes)
    }
    global_maximum = max(maximum_by_student.values(), default=0)

    return {
        "schema_version": "1.0",
        "generated_by": "uctp-sa",
        "created_at": utc_now(),
        "report_version": REPORT_VERSION,
        "feasible": hard_conflicts == 0,
        "hard_conflicts": hard_conflicts,
        "conflicts": conflicts,
        "windows": {
            "total": total_windows,
            "daily_average_per_student": daily_average,
            "students_with_one_block_on_at_least_one_day": students_with_less_than_or_equal_one_day,
        },
        "issues": issues,
        "E": E,
        "U": U,
        "maximum_classes": maximum_classes,
        "histogram": histogram,
        "daily_load": {
            "tope_diario": optimization.tope_diario,
            "E": E,
            "U": U,
            "maximum_classes_per_student_day": maximum_classes,
            "maximum_classes_global": global_maximum,
            "maximum_classes_by_student": maximum_by_student,
            "histogram_student_day": histogram,
        },
    }


def build_student_report(instance: dict[str, Any], solution: dict[str, Any], tope_diario: int | None = None) -> dict[str, Any]:
    """Build per-student daily occupancy, windows, and overload metrics."""
    parse_instance(instance)
    assignments = parse_solution(solution)
    days = list(instance["grid"]["days"])
    block_ids = [block["id"] for block in instance["grid"]["time_blocks"]]
    block_order = {block_id: index for index, block_id in enumerate(block_ids)}

    enrollments: dict[str, list[str]] = defaultdict(list)
    for enrollment in instance["enrollments"]:
        enrollments[enrollment["section_id"]].append(enrollment["student_id"])

    occupancy: dict[str, dict[str, list[dict[str, str]]]] = {
        student["id"]: {day: [] for day in days}
        for student in instance["students"]
    }
    for assignment in assignments:
        section_id = assignment.section_id
        for student_id in enrollments.get(section_id, []):
            occupancy.setdefault(student_id, {day: [] for day in days})[assignment.day].append({
                "bloque": assignment.block_id,
                "seccion": section_id,
                "sala": assignment.room_id,
            })

    optimization = optimization_config()
    if tope_diario is not None:
        optimization = optimization_config({"tope_diario": tope_diario})

    students = []
    for student_id in sorted(occupancy):
        total_windows = 0
        days_with_one_class = 0
        excess = 0
        maximum_classes = 0
        day_reports: dict[str, dict[str, Any]] = {}
        for day in days:
            occupied_items = sorted(
                occupancy[student_id][day],
                key=lambda item: block_order.get(item["bloque"], len(block_ids)),
            )
            occupied_ids = {item["bloque"] for item in occupied_items}
            indices = sorted({block_order[item] for item in occupied_ids if item in block_order})
            if len(indices) == 1:
                day_windows = 0
                days_with_one_class += 1
            elif len(indices) > 1:
                day_windows = sum(
                    1 for index in range(indices[0], indices[-1] + 1)
                    if block_ids[index] not in occupied_ids
                )
            else:
                day_windows = 0
            n_classes = len(occupied_ids)
            maximum_classes = max(maximum_classes, n_classes)
            excess += max(0, n_classes - optimization.tope_diario)
            total_windows += day_windows
            day_reports[day] = {
                "bloques_ocupados": occupied_items,
                "n_clases": n_classes,
                "ventanas": day_windows,
            }

        students.append({
            "id": student_id,
            "ventanas_total": total_windows,
            "dias_con_una_clase": days_with_one_class,
            "exceso_sobre_tope": excess,
            "max_clases_dia": maximum_classes,
            "dias": day_reports,
        })

    return {
        "schema_version": "1.0",
        "generated_by": "uctp-sa",
        "created_at": utc_now(),
        "estudiantes": students,
    }
