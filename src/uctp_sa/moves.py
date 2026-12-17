from __future__ import annotations

from dataclasses import dataclass
from random import Random
from typing import Any


@dataclass(frozen=True)
class Move:
    kind: str
    changes: dict[str, dict[str, str]]


class FeasibleMoves:
    def __init__(self, instance: dict[str, Any], assignments: dict[str, dict[str, str]], rng: Random):
        self.instance = instance
        self.assignments = assignments
        self.rng = rng
        self.sections = {s["id"]: s for s in instance["sections"]}
        self.sessions = {s["id"]: s for s in instance["sessions"]}
        self.rooms = {r["id"]: r for r in instance["rooms"]}
        self.days = list(instance["grid"]["days"])
        self.blocks = [b["id"] for b in instance["grid"]["time_blocks"]]
        self.availability = {
            (x["teacher_id"], x["day"], x["block_id"])
            for x in instance["teacher_availability"]
        }
        self.section_students: dict[str, list[str]] = {}
        for section in instance["sections"]:
            self.section_students[section["id"]] = []
        for enrollment in instance["enrollments"]:
            self.section_students.setdefault(enrollment["section_id"], []).append(enrollment["student_id"])

        self._slot_count = len(self.days) * len(self.blocks)
        self._day_index = {day: index for index, day in enumerate(self.days)}
        self._block_index = {block: index for index, block in enumerate(self.blocks)}
        self.student_masks: dict[str, int] = {student["id"]: 0 for student in instance["students"]}
        self.teacher_masks: dict[str, int] = {teacher["id"]: 0 for teacher in instance["teachers"]}
        self.room_masks: dict[str, int] = {room_id: 0 for room_id in self.rooms}
        self._student_count_for_section: dict[str, set[str]] = {
            section_id: set(student_ids)
            for section_id, student_ids in self.section_students.items()
        }
        self._rebuild_masks()

    def _slot_index(self, day: str, block_id: str) -> int:
        return self._day_index[day] * len(self.blocks) + self._block_index[block_id]

    def _rebuild_masks(self) -> None:
        self.student_masks = {student["id"]: 0 for student in self.instance["students"]}
        self.teacher_masks = {teacher["id"]: 0 for teacher in self.instance["teachers"]}
        self.room_masks = {room_id: 0 for room_id in self.rooms}
        for assignment in self.assignments.values():
            self._add_assignment(assignment)

    def _add_assignment(self, assignment: dict[str, str]) -> None:
        bit = 1 << self._slot_index(assignment["day"], assignment["block_id"])
        section = self.sections[assignment["section_id"]]
        teacher_id = section["teacher_id"]
        self.teacher_masks[teacher_id] = self.teacher_masks.get(teacher_id, 0) | bit
        self.room_masks[assignment["room_id"]] = self.room_masks.get(assignment["room_id"], 0) | bit
        for student_id in self.section_students[assignment["section_id"]]:
            self.student_masks[student_id] = self.student_masks.get(student_id, 0) | bit

    def _remove_assignment(self, assignment: dict[str, str]) -> None:
        bit = 1 << self._slot_index(assignment["day"], assignment["block_id"])
        section = self.sections[assignment["section_id"]]
        teacher_id = section["teacher_id"]
        self.teacher_masks[teacher_id] = self.teacher_masks.get(teacher_id, 0) & ~bit
        self.room_masks[assignment["room_id"]] = self.room_masks.get(assignment["room_id"], 0) & ~bit
        for student_id in self.section_students[assignment["section_id"]]:
            self.student_masks[student_id] = self.student_masks.get(student_id, 0) & ~bit

    def apply(self, move: Move) -> None:
        for session_id, change in move.changes.items():
            self._remove_assignment(change["old"])
        for session_id, change in move.changes.items():
            self._add_assignment(change["new"])
            self.assignments[session_id] = dict(change["new"])

    def undo(self, move: Move) -> None:
        for session_id, change in move.changes.items():
            self._remove_assignment(change["new"])
        for session_id, change in move.changes.items():
            self._add_assignment(change["old"])
            self.assignments[session_id] = dict(change["old"])

    def _slot_masks(self) -> tuple[dict[tuple[str, str, str], str], dict[tuple[str, str, str], str], dict[str, dict[str, int]]]:
        teachers: dict[tuple[str, str, str], str] = {}
        rooms: dict[tuple[str, str, str], str] = {}
        student_masks: dict[str, dict[str, int]] = {
            student["id"]: {day: 0 for day in self.days}
            for student in self.instance["students"]
        }
        for assignment in self.assignments.values():
            section_id = assignment["section_id"]
            section = self.sections[section_id]
            teacher_id = section["teacher_id"]
            day = assignment["day"]
            block_id = assignment["block_id"]
            room_id = assignment["room_id"]
            teacher_key = (teacher_id, day, block_id)
            room_key = (room_id, day, block_id)
            teachers[teacher_key] = teacher_id
            rooms[room_key] = room_id
            block_index = self.blocks.index(block_id)
            for student_id in self.section_students[section_id]:
                student_masks[student_id][day] |= 1 << block_index
        return teachers, rooms, student_masks

    def is_factible(self) -> bool:
        teacher_slots: set[tuple[str, str, str]] = set()
        room_slots: set[tuple[str, str, str]] = set()
        student_slots: set[tuple[str, str, str]] = set()
        section_days: dict[str, set[str]] = {}

        for assignment in self.assignments.values():
            section_id = assignment["section_id"]
            section = self.sections[section_id]
            teacher_id = section["teacher_id"]
            day = assignment["day"]
            block_id = assignment["block_id"]
            room_id = assignment["room_id"]

            if (teacher_id, day, block_id) not in self.availability:
                return False
            teacher_key = (teacher_id, day, block_id)
            if teacher_key in teacher_slots:
                return False
            teacher_slots.add(teacher_key)

            if room_id not in self.rooms:
                return False
            room_key = (room_id, day, block_id)
            if room_key in room_slots:
                return False
            room_slots.add(room_key)

            students = self.section_students[section_id]
            if self.rooms[room_id]["capacity"] < max(len(students), section["capacity"]):
                return False

            section_days.setdefault(section_id, set()).add(day)
            for student_id in students:
                student_key = (student_id, day, block_id)
                if student_key in student_slots:
                    return False
                student_slots.add(student_key)

        sessions_by_section = self._sessions_by_section()
        if len(section_days) != len(sessions_by_section):
            return False
        for section_id, session_ids in sessions_by_section.items():
            if len(section_days.get(section_id, set())) != len(session_ids):
                return False
        return len(self.assignments) == len(self.sessions)

    def section_student_sections(self, student_id: str) -> set[str]:
        return {
            section_id
            for section_id, student_ids in self.section_students.items()
            if student_id in student_ids
        }

    def _sessions_by_section(self) -> dict[str, list[str]]:
        result: dict[str, list[str]] = {}
        for session in self.instance["sessions"]:
            result.setdefault(session["section_id"], []).append(session["id"])
        return result

    def move(self) -> Move | None:
        session_ids = sorted(self.assignments)
        self.rng.shuffle(session_ids)
        for session_id in session_ids:
            old = dict(self.assignments[session_id])
            section_id = old["section_id"]
            section = self.sections[section_id]
            teacher_id = section["teacher_id"]
            students = self.section_students[section_id]

            sibling_days = {
                a["day"]
                for sid, a in self.assignments.items()
                if sid != session_id and a["section_id"] == section_id
            }

            own_bit = 1 << self._slot_index(old["day"], old["block_id"])
            teacher_busy_mask = self.teacher_masks[teacher_id] & ~own_bit
            student_busy_mask = 0
            for student_id in students:
                student_busy_mask |= self.student_masks[student_id] & ~own_bit

            destinations: list[tuple[str, str, str]] = []
            for day in self.days:
                if day in sibling_days:
                    continue
                for block_id in self.blocks:
                    bit = 1 << self._slot_index(day, block_id)
                    if (teacher_id, day, block_id) not in self.availability:
                        continue
                    if teacher_busy_mask & bit:
                        continue
                    if student_busy_mask & bit:
                        continue
                    for room_id, room in sorted(self.rooms.items(), key=lambda item: (item[1]["capacity"], item[0])):
                        if room["capacity"] < max(len(students), section["capacity"]):
                            continue
                        if self.room_masks[room_id] & bit:
                            continue
                        destinations.append((day, block_id, room_id))
                        break

            if not destinations:
                continue
            day, block_id, room_id = destinations[self.rng.randrange(len(destinations))]
            new = dict(old)
            new.update({"day": day, "block_id": block_id, "room_id": room_id})
            if new == old:
                continue
            move = Move("move", {session_id: {"old": old, "new": new}})
            self.apply(move)
            if self.is_factible():
                self.undo(move)
                return move
            self.undo(move)
        return None

    def interchange(self) -> Move | None:
        session_ids = sorted(self.assignments)
        if len(session_ids) < 2:
            return None
        first_id = self.rng.choice(session_ids)
        second_id = self.rng.choice([sid for sid in session_ids if sid != first_id])

        first_old = dict(self.assignments[first_id])
        second_old = dict(self.assignments[second_id])
        first_new = dict(first_old)
        first_new.update({"day": second_old["day"], "block_id": second_old["block_id"], "room_id": second_old["room_id"]})
        second_new = dict(second_old)
        second_new.update({"day": first_old["day"], "block_id": first_old["block_id"], "room_id": first_old["room_id"]})

        move = Move("interchange", {
            first_id: {"old": first_old, "new": first_new},
            second_id: {"old": second_old, "new": second_new},
        })
        self.apply(move)
        if self.is_factible():
            self.undo(move)
            return move
        self.undo(move)
        return None

    def reassign_room(self) -> Move | None:
        session_ids = sorted(self.assignments)
        self.rng.shuffle(session_ids)
        teachers, rooms, _ = self._slot_masks()
        for session_id in session_ids:
            old = dict(self.assignments[session_id])
            section = self.sections[old["section_id"]]
            students = self.section_students[old["section_id"]]
            candidates = []
            for room_id, room in sorted(self.rooms.items(), key=lambda item: (item[1]["capacity"], item[0])):
                if room_id == old["room_id"]:
                    continue
                if room["capacity"] < max(len(students), section["capacity"]):
                    continue
                key = (room_id, old["day"], old["block_id"])
                if key not in rooms:
                    candidates.append(room_id)
            if not candidates:
                continue
            new = dict(old)
            new["room_id"] = candidates[self.rng.randrange(len(candidates))]
            move = Move("reassign_room", {session_id: {"old": old, "new": new}})
            self.apply(move)
            if self.is_factible():
                self.undo(move)
                return move
            self.undo(move)
        return None

    def proposal(self, move_move=55, move_interchange=35, move_room=10) -> Move | None:
        total = move_move + move_interchange + move_room
        if total <= 0:
            raise ValueError("Las proporciones de movimientos deben sumar al menos 1")
        choice = self.rng.randrange(total)
        if choice < move_move:
            return self.move()
        if choice < move_move + move_interchange:
            return self.interchange()
        return self.reassign_room()

def daily_overload_metrics(instance: dict[str, Any], assignments: dict[str, dict[str, str]], tope_diario: int = 4) -> tuple[int, int, int]:
    section_students: dict[str, list[str]] = {}
    for section in instance["sections"]:
        section_students[section["id"]] = []
    for enrollment in instance["enrollments"]:
        section_students.setdefault(enrollment["section_id"], []).append(enrollment["student_id"])

    counts: dict[str, dict[str, set[str]]] = {
        student["id"]: {day: set() for day in instance["grid"]["days"]}
        for student in instance["students"]
    }
    for assignment in assignments.values():
        for student_id in section_students.get(assignment["section_id"], []):
            counts[student_id][assignment["day"]].add(assignment["block_id"])

    E = 0
    U = 0
    maximum = 0
    for schedule in counts.values():
        for occupied in schedule.values():
            count = len(occupied)
            maximum = max(maximum, count)
            if count == 1:
                U += 1
            if count > tope_diario:
                E += count - tope_diario
    return E, U, maximum
