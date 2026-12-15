from __future__ import annotations
from collections import Counter, defaultdict
from typing import Any

from .domain import ContractError, parse_instance, parse_solution

def validate_instance(instance: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    try:
        parse_instance(instance)
    except ContractError as exc:
        errors.append(str(exc))
        return errors

    required = [
        "metadata", "grid", "students", "teachers", "rooms", "sections",
        "sessions", "enrollments", "teacher_availability"
    ]
    for key in required:
        if key not in instance:
            errors.append(f"Falta el campo obligatorio '{key}'")
    if errors:
        return errors

    def unique_ids(items: list[dict[str, Any]], label: str) -> set[str]:
        ids = [x.get("id") for x in items]
        duplicates = [x for x, n in Counter(ids).items() if n > 1]
        if None in ids:
            errors.append(f"{label}: hay elementos sin id")
        if duplicates:
            errors.append(f"{label}: ids duplicados {duplicates[:5]}")
        return set(ids)

    days = instance["grid"].get("days", [])
    blocks = instance["grid"].get("time_blocks", [])
    if not days or not blocks:
        errors.append("La grilla debe contener días y bloques")
    student_ids = unique_ids(instance["students"], "students")
    teacher_ids = unique_ids(instance["teachers"], "teachers")
    room_ids = unique_ids(instance["rooms"], "rooms")
    section_ids = unique_ids(instance["sections"], "sections")
    session_ids = unique_ids(instance["sessions"], "sessions")
    block_ids = {b.get("id") for b in blocks}

    for section in instance["sections"]:
        if section.get("teacher_id") not in teacher_ids:
            errors.append(f"Sección {section.get('id')}: docente inexistente")
    for session in instance["sessions"]:
        if session.get("section_id") not in section_ids:
            errors.append(f"Sesión {session.get('id')}: sección inexistente")
    for enrollment in instance["enrollments"]:
        if enrollment.get("student_id") not in student_ids:
            errors.append("Inscripción con estudiante inexistente")
        if enrollment.get("section_id") not in section_ids:
            errors.append("Inscripción con sección inexistente")
    for item in instance["teacher_availability"]:
        if item.get("teacher_id") not in teacher_ids:
            errors.append("Disponibilidad con docente inexistente")
        if item.get("day") not in days or item.get("block_id") not in block_ids:
            errors.append("Disponibilidad fuera de la grilla")
    for room in instance["rooms"]:
        if not isinstance(room.get("capacity"), int) or room["capacity"] <= 0:
            errors.append(f"Sala {room.get('id')}: capacidad inválida")
    return errors

def validate_solution(instance: dict[str, Any], solution: dict[str, Any]) -> list[str]:
    """Basic independent feasibility check for a UCTP-SA solution."""
    errors = validate_instance(instance)
    if errors:
        return errors
    try:
        parsed_assignments = parse_solution(solution)
    except ContractError as exc:
        return [str(exc)]
    assignments = [
        {
            "session_id": a.session_id,
            "section_id": a.section_id,
            "teacher_id": a.teacher_id,
            "day": a.day,
            "block_id": a.block_id,
            "room_id": a.room_id,
        }
        for a in parsed_assignments
    ]
    sessions = {s["id"]: s for s in instance["sessions"]}
    sections = {s["id"]: s for s in instance["sections"]}
    rooms = {r["id"]: r for r in instance["rooms"]}
    availability = {
        (x["teacher_id"], x["day"], x["block_id"])
        for x in instance["teacher_availability"]
    }
    enrollments = defaultdict(list)
    for e in instance["enrollments"]:
        enrollments[e["section_id"]].append(e["student_id"])

    if len(assignments) != len(sessions):
        errors.append("La solución no asigna exactamente todas las sesiones")
    seen_sessions = set()
    teacher_slots, room_slots, student_slots = set(), set(), set()
    section_days = defaultdict(set)

    for a in assignments:
        sid = a.get("session_id")
        if sid not in sessions:
            errors.append(f"Sesión desconocida en solución: {sid}")
            continue
        if sid in seen_sessions:
            errors.append(f"Sesión duplicada: {sid}")
        seen_sessions.add(sid)
        section_id = sessions[sid]["section_id"]
        section = sections[section_id]
        teacher_id = section["teacher_id"]
        day, block, room_id = a.get("day"), a.get("block_id"), a.get("room_id")
        if a.get("section_id") != section_id:
            errors.append(f"Sección incorrecta para {sid}")
        if a.get("teacher_id") != teacher_id:
            errors.append(f"Docente incorrecto para {sid}")
        if room_id not in rooms:
            errors.append(f"Sala inexistente para {sid}")
            continue
        if day not in instance["grid"]["days"] or block not in {
            b["id"] for b in instance["grid"]["time_blocks"]
        }:
            errors.append(f"Bloque fuera de grilla para {sid}")
            continue
        if (teacher_id, day, block) not in availability:
            errors.append(f"Docente no disponible para {sid}")
        tkey, rkey = (teacher_id, day, block), (room_id, day, block)
        if tkey in teacher_slots:
            errors.append(f"Choque de docente en {day}/{block}")
        if rkey in room_slots:
            errors.append(f"Choque de sala en {day}/{block}")
        teacher_slots.add(tkey)
        room_slots.add(rkey)
        section_days[section_id].add(day)
        for student_id in enrollments[section_id]:
            skey = (student_id, day, block)
            if skey in student_slots:
                errors.append(f"Choque de estudiante {student_id} en {day}/{block}")
            student_slots.add(skey)
        enrolled_count = section.get("enrolled_count")
        if enrolled_count is None:
            enrolled_count = len(enrollments[section_id])
        if rooms[room_id]["capacity"] < enrolled_count:
            errors.append(f"Aforo insuficiente para {sid}")
    for section_id, days in section_days.items():
        if len(days) != len([
            s for s in instance["sessions"] if s["section_id"] == section_id
        ]):
            errors.append(f"Sesiones de {section_id} no están en días distintos")
    return errors
