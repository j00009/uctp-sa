from __future__ import annotations
from collections import defaultdict
from dataclasses import asdict
from random import Random
from typing import Any
from .config import GeneratorConfig
from .domain import INSTANCE_SCHEMA_VERSION, SOLUTION_SCHEMA_VERSION
from .contracts.io import add_solution_identity, utc_now

class GenerationError(RuntimeError):
    pass

def _new_id(prefix: str, number: int) -> str:
    return f"{prefix}{number:04d}"

def generate_instance(config: GeneratorConfig) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return (instance, feasible reference solution), using only deterministic RNG."""
    cfg = config.normalized()
    rng = Random(cfg.seed)
    days = cfg.days
    blocks = cfg.time_blocks
    block_ids = [b["id"] for b in blocks]

    teachers = [{"id": _new_id("T", i + 1)} for i in range(cfg.teachers)]
    rooms = []
    for i in range(cfg.rooms):
        # Capacidades variadas para que el problema incluya aforos.
        rooms.append({"id": _new_id("R", i + 1), "capacity": rng.choice([40, 50, 60])})

    sections = []
    for i in range(cfg.sections):
        sections.append({
            "id": _new_id("SEC", i + 1),
            "teacher_id": teachers[i % cfg.teachers]["id"],
            "capacity": rng.choice([20, 25, 30, 35, 40]),
        })

    sessions = []
    for section in sections:
        for n in range(cfg.sessions_per_section):
            sessions.append({
                "id": f"{section['id']}_S{n + 1}",
                "section_id": section["id"],
                "session_number": n + 1,
            })

    # Disponibilidad docente: se genera antes de calendarizar.
    availability = []
    available_set = set()
    for teacher in teachers:
        for day in days:
            for block in block_ids:
                allowed = rng.random() <= cfg.teacher_availability_ratio
                if allowed:
                    availability.append({
                        "teacher_id": teacher["id"],
                        "day": day,
                        "block_id": block,
                    })
                    available_set.add((teacher["id"], day, block))

    # Buscar una asignación de referencia que respete docente, sala, aforo y
    # la regla de días distintos entre sesiones de una misma sección.
    # Se construye sobre disponibilidad generada; si no resulta, se reintenta
    # con disponibilidad completa para no producir instancias sin testigo.
    reference = _build_feasible_schedule(
        sessions, sections, rooms, days, block_ids, available_set, rng
    )
    availability_fallback = False
    if reference is None:
        availability_fallback = True
        availability = [
            {"teacher_id": t["id"], "day": d, "block_id": b}
            for t in teachers for d in days for b in block_ids
        ]
        available_set = {(x["teacher_id"], x["day"], x["block_id"]) for x in availability}
        reference = _build_feasible_schedule(
            sessions, sections, rooms, days, block_ids, available_set, rng
        )
    if reference is None:
        raise GenerationError(
            "No se pudo construir una solución factible. Aumenta días, bloques o salas."
        )

    # Inscripciones se crean después de conocer la solución testigo. Así se
    # evitan choques estudiante/horario en la instancia inicial.
    section_by_id = {s["id"]: s for s in sections}
    session_by_section = defaultdict(list)
    for assignment in reference["assignments"]:
        session_by_section[assignment["section_id"]].append(assignment)

    enrollments = []
    student_ids = [_new_id("EST", i + 1) for i in range(cfg.students)]
    section_ids = [s["id"] for s in sections]
    occupied_by_student: dict[str, set[tuple[str, str]]] = {sid: set() for sid in student_ids}
    section_students: dict[str, list[str]] = defaultdict(list)

    for student_id in student_ids:
        target = rng.randint(
            cfg.student_enrollments_min,
            min(cfg.student_enrollments_max, cfg.sections)
        )
        candidates = section_ids[:]
        rng.shuffle(candidates)
        chosen = 0
        for section_id in candidates:
            if chosen >= target:
                break
            section_slots = {
                (a["day"], a["block_id"]) for a in session_by_section[section_id]
            }
            if (
                occupied_by_student[student_id].isdisjoint(section_slots)
                and len(section_students[section_id]) < section_by_id[section_id]["capacity"]
            ):
                enrollments.append({"student_id": student_id, "section_id": section_id})
                occupied_by_student[student_id].update(section_slots)
                section_students[section_id].append(student_id)
                chosen += 1

    # Cada sección tiene una matrícula no vacía en la medida de lo posible.
    # Añadimos estudiantes compatibles si alguna sección quedó sin inscritos.
    for section_id in section_ids:
        if section_students[section_id]:
            continue
        slots = {(a["day"], a["block_id"]) for a in session_by_section[section_id]}
        compatible = [
            sid for sid in student_ids
            if occupied_by_student[sid].isdisjoint(slots)
        ]
        if compatible:
            sid = compatible[0]
            enrollments.append({"student_id": sid, "section_id": section_id})
            occupied_by_student[sid].update(slots)
            section_students[section_id].append(sid)

    for section in sections:
        section["enrolled_count"] = len(section_students[section["id"]])

    instance = {
        "schema_version": INSTANCE_SCHEMA_VERSION,
        "generated_by": "uctp-sa",
        "created_at": utc_now(),
        "metadata": {
            "instance_id": f"uctp-{cfg.seed}",
            "seed": cfg.seed,
            "generator_version": "0.1.0",
            "availability_fallback_used": availability_fallback,
        },
        "grid": {"days": days, "time_blocks": blocks},
        "students": [{"id": sid} for sid in student_ids],
        "teachers": teachers,
        "rooms": rooms,
        "sections": sections,
        "sessions": sessions,
        "enrollments": enrollments,
        "teacher_availability": availability,
    }
    reference = add_solution_identity(instance, reference)
    return instance, reference

def _build_feasible_schedule(
    sessions: list[dict[str, Any]],
    sections: list[dict[str, Any]],
    rooms: list[dict[str, Any]],
    days: list[str],
    blocks: list[str],
    availability: set[tuple[str, str, str]],
    rng: Random,
) -> dict[str, Any] | None:
    section_map = {s["id"]: s for s in sections}
    room_order = rooms[:]
    rng.shuffle(room_order)
    teacher_busy: set[tuple[str, str, str]] = set()
    room_busy: set[tuple[str, str, str]] = set()
    section_days: dict[str, set[str]] = defaultdict(set)
    assignments: list[dict[str, str]] = []

    # Backtracking para garantizar un testigo; sesiones con dominios más
    # restringidos se prueban primero.
    ordered = sessions[:]
    rng.shuffle(ordered)
    ordered.sort(key=lambda x: len(availability))
    candidates_map = {}
    for session in ordered:
        teacher_id = section_map[session["section_id"]]["teacher_id"]
        candidates = [
            (d, b, r["id"]) for d in days for b in blocks for r in room_order
            if (teacher_id, d, b) in availability
            and r["capacity"] >= section_map[session["section_id"]]["capacity"]
        ]
        rng.shuffle(candidates)
        candidates_map[session["id"]] = candidates

    def backtrack(index: int) -> bool:
        if index == len(ordered):
            return True
        session = ordered[index]
        section_id = session["section_id"]
        teacher_id = section_map[section_id]["teacher_id"]
        for day, block, room_id in candidates_map[session["id"]]:
            tkey = (teacher_id, day, block)
            rkey = (room_id, day, block)
            if tkey in teacher_busy or rkey in room_busy:
                continue
            if day in section_days[section_id]:
                continue
            teacher_busy.add(tkey)
            room_busy.add(rkey)
            section_days[section_id].add(day)
            assignments.append({
                "session_id": session["id"],
                "section_id": section_id,
                "teacher_id": teacher_id,
                "day": day,
                "block_id": block,
                "room_id": room_id,
            })
            if backtrack(index + 1):
                return True
            assignments.pop()
            teacher_busy.remove(tkey)
            room_busy.remove(rkey)
            section_days[section_id].remove(day)
        return False

    if not backtrack(0):
        return None
    assignments.sort(key=lambda x: x["session_id"])
    return {"solution_version": SOLUTION_SCHEMA_VERSION, "assignments": assignments}
