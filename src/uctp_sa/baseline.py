from __future__ import annotations

from collections import defaultdict
from random import Random
from typing import Any

from .contracts.io import add_solution_identity


class BaselineFailure(RuntimeError):
    pass


def build_greedy_baseline(instance: dict[str, Any], seed: int | None = None) -> dict[str, Any]:
    """Build an independent deterministic greedy feasible schedule.

    The generated reference solution is not read or used here.
    """
    if seed is None:
        seed = int(instance.get("metadata", {}).get("seed", 0))
    rng = Random(seed)

    sections = {s["id"]: s for s in instance["sections"]}
    rooms = sorted(instance["rooms"], key=lambda r: (r["capacity"], r["id"]))
    days = list(instance["grid"]["days"])
    blocks = [b["id"] for b in instance["grid"]["time_blocks"]]

    student_sections: dict[str, list[str]] = defaultdict(list)
    section_students: dict[str, list[str]] = defaultdict(list)
    for enrollment in instance["enrollments"]:
        student_sections[enrollment["student_id"]].append(enrollment["section_id"])
        section_students[enrollment["section_id"]].append(enrollment["student_id"])

    availability = {
        (x["teacher_id"], x["day"], x["block_id"])
        for x in instance["teacher_availability"]
    }

    session_by_section: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for session in instance["sessions"]:
        session_by_section[session["section_id"]].append(session)

    teacher_busy: set[tuple[str, str, str]] = set()
    room_busy: set[tuple[str, str, str]] = set()
    student_busy: set[tuple[str, str, str]] = set()
    assignments: dict[str, dict[str, str]] = {}
    remaining = set(session_by_section)

    def pair_candidates(section_id: str) -> list[tuple[dict[str, str], dict[str, str]]]:
        section = sections[section_id]
        teacher_id = section["teacher_id"]
        students = section_students[section_id]
        enrolled_count = len(students)
        section_sessions = sorted(session_by_section[section_id], key=lambda s: s["session_number"])
        slots: list[tuple[str, str, str]] = []
        for day in days:
            for block_id in blocks:
                teacher_key = (teacher_id, day, block_id)
                if teacher_key not in availability or teacher_key in teacher_busy:
                    continue
                if any((student_id, day, block_id) in student_busy for student_id in students):
                    continue
                for room in rooms:
                    if room["capacity"] < max(enrolled_count, section["capacity"]):
                        continue
                    if (room["id"], day, block_id) not in room_busy:
                        slots.append((day, block_id, room["id"]))
                        break

        result: list[tuple[dict[str, str], dict[str, str]]] = []
        for first_day, first_block, first_room in slots:
            for second_day, second_block, second_room in slots:
                if second_day == first_day:
                    continue
                first = {"session_id": section_sessions[0]["id"], "section_id": section_id, "teacher_id": teacher_id, "day": first_day, "block_id": first_block, "room_id": first_room}
                second = {"session_id": section_sessions[1]["id"], "section_id": section_id, "teacher_id": teacher_id, "day": second_day, "block_id": second_block, "room_id": second_room}
                result.append((first, second))
        return result

    def backtrack(left: set[str]) -> bool:
        if not left:
            return True

        choices: list[tuple[int, str, list[tuple[dict[str, str], dict[str, str]]]]] = []
        for section_id in sorted(left):
            candidates = pair_candidates(section_id)
            if not candidates:
                return False
            choices.append((len(candidates), section_id, candidates))

        _, section_id, candidates = min(choices, key=lambda choice: (choice[0], choice[1]))
        rng.shuffle(candidates)
        section = sections[section_id]
        teacher_id = section["teacher_id"]
        students = section_students[section_id]

        for first, second in candidates:
            pair_slots = [(first["day"], first["block_id"], first["room_id"]), (second["day"], second["block_id"], second["room_id"])]
            teacher_keys = [(teacher_id, day, block) for day, block, _ in pair_slots]
            room_keys = [(room_id, day, block) for day, block, room_id in pair_slots]
            student_keys = [(student_id, day, block) for day, block, _ in pair_slots for student_id in students]
            if any(key in teacher_busy for key in teacher_keys) or any(key in room_busy for key in room_keys):
                continue
            if any(key in student_busy for key in student_keys):
                continue

            teacher_busy.update(teacher_keys)
            room_busy.update(room_keys)
            student_busy.update(student_keys)
            assignments[first["session_id"]] = first
            assignments[second["session_id"]] = second

            if backtrack(left - {section_id}):
                return True

            del assignments[first["session_id"]]
            del assignments[second["session_id"]]
            student_busy.difference_update(student_keys)
            room_busy.difference_update(room_keys)
            teacher_busy.difference_update(teacher_keys)
        return False

    if not backtrack(remaining):
        raise BaselineFailure("La línea base voraz no encontró una solución factible")

    solution_assignments = [assignments[session["id"]] for session in sorted(instance["sessions"], key=lambda s: s["id"])]
    return add_solution_identity(instance, {"solution_version": "1.0", "assignments": solution_assignments})
