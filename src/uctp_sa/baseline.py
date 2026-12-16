from __future__ import annotations

import time
from collections import defaultdict
from random import Random
from typing import Any

from .contracts.io import add_solution_identity


class BaselineFailure(RuntimeError):
    pass


class _RestartBudgetExceeded(Exception):
    pass


def build_greedy_baseline(
    instance: dict[str, Any],
    seed: int | None = None,
    time_limit_seconds: float = 30.0,
    max_backtracks_per_restart: int = 800,
    max_restarts: int = 5,
) -> dict[str, Any]:
    """Build an independent deterministic greedy feasible schedule.

    Uses MRV + LCV bounded backtracking, followed by conflict-repair ejection
    when a large instance (medium/high) hits a greedy dead-end, bounded by
    time_limit_seconds. The generated reference solution is never read or used.
    """
    if seed is None:
        seed = int(instance.get("metadata", {}).get("seed", 0))
    rng = Random(seed)
    started = time.monotonic()

    sections = {s["id"]: s for s in instance["sections"]}
    rooms = sorted(instance["rooms"], key=lambda r: (r["capacity"], r["id"]))
    days = list(instance["grid"]["days"])
    blocks = [b["id"] for b in instance["grid"]["time_blocks"]]

    section_students: dict[str, list[str]] = defaultdict(list)
    for enrollment in instance["enrollments"]:
        section_students[enrollment["section_id"]].append(enrollment["student_id"])

    availability = {
        (x["teacher_id"], x["day"], x["block_id"])
        for x in instance["teacher_availability"]
    }

    session_by_section: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for session in instance["sessions"]:
        session_by_section[session["section_id"]].append(session)

    section_rooms: dict[str, list[str]] = {}
    for section_id, section in sections.items():
        min_cap = max(len(section_students[section_id]), section["capacity"])
        section_rooms[section_id] = [r["id"] for r in rooms if r["capacity"] >= min_cap]

    remaining = sorted(session_by_section)

    def available_slots(
        section_id: str,
        teacher_busy: set[tuple[str, str, str]],
        room_busy: set[tuple[str, str, str]],
        student_busy: set[tuple[str, str, str]],
    ) -> list[tuple[str, str, str]]:
        teacher_id = sections[section_id]["teacher_id"]
        students = section_students[section_id]
        compat_rooms = section_rooms[section_id]
        slots: list[tuple[str, str, str]] = []
        for day in days:
            for block_id in blocks:
                teacher_key = (teacher_id, day, block_id)
                if teacher_key not in availability or teacher_key in teacher_busy:
                    continue
                if any((student_id, day, block_id) in student_busy for student_id in students):
                    continue
                for room_id in compat_rooms:
                    if (room_id, day, block_id) not in room_busy:
                        slots.append((day, block_id, room_id))
                        break
        return slots

    def count_distinct_day_pairs(slots: list[tuple[str, str, str]]) -> int:
        day_counts: dict[str, int] = defaultdict(int)
        for day, _, _ in slots:
            day_counts[day] += 1
        total = len(slots)
        return sum(c * (total - c) for c in day_counts.values())

    def build_pairs(
        section_id: str, slots: list[tuple[str, str, str]]
    ) -> list[tuple[dict[str, str], dict[str, str]]]:
        teacher_id = sections[section_id]["teacher_id"]
        section_sessions = sorted(session_by_section[section_id], key=lambda s: s["session_number"])
        s0, s1 = section_sessions[0]["id"], section_sessions[1]["id"]
        result: list[tuple[dict[str, str], dict[str, str]]] = []
        for first_day, first_block, first_room in slots:
            for second_day, second_block, second_room in slots:
                if second_day == first_day:
                    continue
                first = {
                    "session_id": s0,
                    "section_id": section_id,
                    "teacher_id": teacher_id,
                    "day": first_day,
                    "block_id": first_block,
                    "room_id": first_room,
                }
                second = {
                    "session_id": s1,
                    "section_id": section_id,
                    "teacher_id": teacher_id,
                    "day": second_day,
                    "block_id": second_block,
                    "room_id": second_room,
                }
                result.append((first, second))
        return result

    def repair_partial(
        placed: dict[str, tuple[dict[str, str], dict[str, str]]],
        unplaced: list[str],
    ) -> dict[str, tuple[dict[str, str], dict[str, str]]] | None:
        """Min-conflicts ejection repair for sections that could not be placed greedily."""
        teacher_owner: dict[tuple[str, str, str], str] = {}
        room_owner: dict[tuple[str, str, str], str] = {}
        student_owner: dict[tuple[str, str, str], str] = {}

        def assign_sec(sec_id: str, first: dict[str, str], second: dict[str, str]) -> None:
            placed[sec_id] = (first, second)
            teacher_id = sections[sec_id]["teacher_id"]
            students = section_students[sec_id]
            for a in (first, second):
                d, b, r = a["day"], a["block_id"], a["room_id"]
                teacher_owner[(teacher_id, d, b)] = sec_id
                room_owner[(r, d, b)] = sec_id
                for stu in students:
                    student_owner[(stu, d, b)] = sec_id

        def unassign_sec(sec_id: str) -> None:
            first, second = placed.pop(sec_id)
            teacher_id = sections[sec_id]["teacher_id"]
            students = section_students[sec_id]
            for a in (first, second):
                d, b, r = a["day"], a["block_id"], a["room_id"]
                teacher_owner.pop((teacher_id, d, b), None)
                room_owner.pop((r, d, b), None)
                for stu in students:
                    student_owner.pop((stu, d, b), None)

        for sec_id, (f, s) in list(placed.items()):
            assign_sec(sec_id, f, s)

        queue = list(unplaced)
        rng.shuffle(queue)
        steps = 0
        max_steps = max(12000, len(sections) * 250)
        recent_evicted: list[str] = []

        while queue and steps < max_steps:
            if time.monotonic() - started >= time_limit_seconds:
                return None
            steps += 1
            sec_id = queue.pop(0)
            teacher_id = sections[sec_id]["teacher_id"]
            students = section_students[sec_id]
            compat_rooms = section_rooms[sec_id]
            section_sessions = sorted(
                session_by_section[sec_id], key=lambda s: s["session_number"]
            )
            s0, s1 = section_sessions[0]["id"], section_sessions[1]["id"]

            # Collect single-slot options with their conflicting section IDs
            slot_options: list[tuple[int, float, str, str, str, set[str]]] = []
            for day in days:
                for block_id in blocks:
                    if (teacher_id, day, block_id) not in availability:
                        continue
                    base_conflicts: set[str] = set()
                    t_own = teacher_owner.get((teacher_id, day, block_id))
                    if t_own:
                        base_conflicts.add(t_own)
                    for stu in students:
                        s_own = student_owner.get((stu, day, block_id))
                        if s_own:
                            base_conflicts.add(s_own)

                    # Pick the room with minimum conflicts (prefer free room)
                    best_room: str | None = None
                    best_room_conflicts: set[str] | None = None
                    for room_id in compat_rooms:
                        r_own = room_owner.get((room_id, day, block_id))
                        if r_own is None:
                            best_room = room_id
                            best_room_conflicts = base_conflicts
                            break
                        c_set = base_conflicts | {r_own}
                        if best_room_conflicts is None or len(c_set) < len(best_room_conflicts):
                            best_room = room_id
                            best_room_conflicts = c_set

                    if best_room is not None and best_room_conflicts is not None:
                        slot_options.append(
                            (
                                len(best_room_conflicts),
                                rng.random(),
                                day,
                                block_id,
                                best_room,
                                best_room_conflicts,
                            )
                        )

            if len(slot_options) < 2:
                return None

            # Keep up to 4 best slots per day so all days remain represented
            by_day: dict[str, list[tuple[int, float, str, str, str, set[str]]]] = defaultdict(list)
            for opt in slot_options:
                by_day[opt[2]].append(opt)
            top_slots: list[tuple[int, float, str, str, str, set[str]]] = []
            for day_list in by_day.values():
                day_list.sort(key=lambda x: (x[0], x[1]))
                top_slots.extend(day_list[:4])

            pair_options: list[tuple[int, int, float, tuple[str, str, str], tuple[str, str, str], set[str]]] = []
            for i in range(len(top_slots)):
                _, _, d1, b1, r1, c1 = top_slots[i]
                for j in range(i + 1, len(top_slots)):
                    _, _, d2, b2, r2, c2 = top_slots[j]
                    if d1 == d2:
                        continue
                    evict = c1 | c2
                    tabu_hits = sum(1 for ev in evict if ev in recent_evicted[-6:])
                    pair_options.append((tabu_hits, len(evict), rng.random(), (d1, b1, r1), (d2, b2, r2), evict))

            if not pair_options:
                return None

            pair_options.sort(key=lambda x: (x[0], x[1], x[2]))
            pick_idx = 0 if len(pair_options) == 1 or rng.random() > 0.1 else rng.randrange(min(3, len(pair_options)))
            _, _, _, (d1, b1, r1), (d2, b2, r2), evict = pair_options[pick_idx]
            for ev in sorted(evict):
                unassign_sec(ev)
                queue.append(ev)
                recent_evicted.append(ev)
            if len(recent_evicted) > 20:
                recent_evicted = recent_evicted[-20:]

            assign_sec(
                sec_id,
                {
                    "session_id": s0,
                    "section_id": sec_id,
                    "teacher_id": teacher_id,
                    "day": d1,
                    "block_id": b1,
                    "room_id": r1,
                },
                {
                    "session_id": s1,
                    "section_id": sec_id,
                    "teacher_id": teacher_id,
                    "day": d2,
                    "block_id": b2,
                    "room_id": r2,
                },
            )

        return placed if not queue else None

    effective_max_backtracks = min(max_backtracks_per_restart, max(120, 20000 // max(1, len(sections))))
    for _restart in range(max_restarts):
        if time.monotonic() - started >= time_limit_seconds:
            raise BaselineFailure(
                f"La línea base voraz superó el límite de tiempo ({time_limit_seconds:.1f}s)"
            )

        teacher_busy: set[tuple[str, str, str]] = set()
        room_busy: set[tuple[str, str, str]] = set()
        student_busy: set[tuple[str, str, str]] = set()
        assignments: dict[str, dict[str, str]] = {}
        best_partial: dict[str, tuple[dict[str, str], dict[str, str]]] = {}
        backtracks = 0

        def snapshot_partial(current_placed: dict[str, tuple[dict[str, str], dict[str, str]]]) -> None:
            nonlocal best_partial
            if len(current_placed) > len(best_partial):
                best_partial = dict(current_placed)

        current_placed: dict[str, tuple[dict[str, str], dict[str, str]]] = {}

        def backtrack(left: set[str]) -> bool:
            nonlocal backtracks
            if not left:
                return True
            if time.monotonic() - started >= time_limit_seconds:
                raise BaselineFailure(
                    f"La línea base voraz superó el límite de tiempo ({time_limit_seconds:.1f}s)"
                )

            best_choice: tuple[int, str, list[tuple[str, str, str]]] | None = None
            for section_id in sorted(left):
                slots = available_slots(section_id, teacher_busy, room_busy, student_busy)
                pair_count = count_distinct_day_pairs(slots)
                if pair_count == 0:
                    snapshot_partial(current_placed)
                    return False
                if best_choice is None or (pair_count, section_id) < (best_choice[0], best_choice[1]):
                    best_choice = (pair_count, section_id, slots)
                    if pair_count <= 2:
                        break

            assert best_choice is not None
            _, section_id, slots = best_choice
            candidates = build_pairs(section_id, slots)

            slot_demand: dict[tuple[str, str], int] = defaultdict(int)
            for other_id in left:
                if other_id == section_id:
                    continue
                other_teacher = sections[other_id]["teacher_id"]
                for day, block_id, _ in slots:
                    if (other_teacher, day, block_id) in availability and (
                        other_teacher,
                        day,
                        block_id,
                    ) not in teacher_busy:
                        slot_demand[(day, block_id)] += 1

            candidates.sort(
                key=lambda pair: (
                    slot_demand[(pair[0]["day"], pair[0]["block_id"])]
                    + slot_demand[(pair[1]["day"], pair[1]["block_id"])],
                    rng.random(),
                )
            )

            teacher_id = sections[section_id]["teacher_id"]
            students = section_students[section_id]

            for first, second in candidates:
                pair_slots = [
                    (first["day"], first["block_id"], first["room_id"]),
                    (second["day"], second["block_id"], second["room_id"]),
                ]
                teacher_keys = [(teacher_id, day, block) for day, block, _ in pair_slots]
                room_keys = [(room_id, day, block) for day, block, room_id in pair_slots]
                student_keys = [
                    (student_id, day, block) for day, block, _ in pair_slots for student_id in students
                ]
                if any(key in teacher_busy for key in teacher_keys) or any(
                    key in room_busy for key in room_keys
                ):
                    continue
                if any(key in student_busy for key in student_keys):
                    continue

                teacher_busy.update(teacher_keys)
                room_busy.update(room_keys)
                student_busy.update(student_keys)
                assignments[first["session_id"]] = first
                assignments[second["session_id"]] = second
                current_placed[section_id] = (first, second)

                if backtrack(left - {section_id}):
                    return True

                current_placed.pop(section_id, None)
                del assignments[first["session_id"]]
                del assignments[second["session_id"]]
                student_busy.difference_update(student_keys)
                room_busy.difference_update(room_keys)
                teacher_busy.difference_update(teacher_keys)

                backtracks += 1
                if backtracks >= effective_max_backtracks:
                    snapshot_partial(current_placed)
                    raise _RestartBudgetExceeded()

            return False

        try:
            if backtrack(set(remaining)):
                solution_assignments = [
                    assignments[session["id"]]
                    for session in sorted(instance["sessions"], key=lambda s: s["id"])
                ]
                return add_solution_identity(
                    instance,
                    {"solution_version": "1.0", "assignments": solution_assignments},
                )
        except _RestartBudgetExceeded:
            unplaced = [s for s in remaining if s not in best_partial]
            repaired = repair_partial(dict(best_partial), unplaced)
            if repaired is not None:
                repaired_assignments: dict[str, dict[str, str]] = {}
                for first, second in repaired.values():
                    repaired_assignments[first["session_id"]] = first
                    repaired_assignments[second["session_id"]] = second
                solution_assignments = [
                    repaired_assignments[session["id"]]
                    for session in sorted(instance["sessions"], key=lambda s: s["id"])
                ]
                return add_solution_identity(
                    instance,
                    {"solution_version": "1.0", "assignments": solution_assignments},
                )

    raise BaselineFailure("La línea base voraz no encontró una solución factible")
