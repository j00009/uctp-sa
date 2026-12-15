from __future__ import annotations

from dataclasses import dataclass
from typing import Any


INSTANCE_SCHEMA_VERSION = "1.0"
SOLUTION_SCHEMA_VERSION = "1.0"


class ContractError(ValueError):
    """Raised when a domain document does not follow the UCTP-SA contract."""


@dataclass(frozen=True)
class TimeBlock:
    id: str
    start: str
    end: str


@dataclass(frozen=True)
class Grid:
    days: tuple[str, ...]
    time_blocks: tuple[TimeBlock, ...]


@dataclass(frozen=True)
class Student:
    id: str


@dataclass(frozen=True)
class Teacher:
    id: str


@dataclass(frozen=True)
class Room:
    id: str
    capacity: int


@dataclass(frozen=True)
class Section:
    id: str
    teacher_id: str
    capacity: int
    enrolled_count: int | None = None


@dataclass(frozen=True)
class Session:
    id: str
    section_id: str
    session_number: int


@dataclass(frozen=True)
class Enrollment:
    student_id: str
    section_id: str


@dataclass(frozen=True)
class TeacherAvailability:
    teacher_id: str
    day: str
    block_id: str


@dataclass(frozen=True)
class Assignment:
    session_id: str
    section_id: str
    teacher_id: str
    day: str
    block_id: str
    room_id: str


def _required_mapping(data: dict[str, Any], field: str) -> dict[str, Any]:
    value = data.get(field)
    if not isinstance(value, dict):
        raise ContractError(f"'{field}' debe ser un objeto JSON")
    return value


def _required_list(data: dict[str, Any], field: str) -> list[Any]:
    value = data.get(field)
    if not isinstance(value, list):
        raise ContractError(f"'{field}' debe ser una lista")
    return value


def _required_id(item: dict[str, Any], field: str) -> str:
    value = item.get(field)
    if not isinstance(value, str) or not value:
        raise ContractError(f"'{field}' debe ser un identificador no vacío")
    return value


def parse_grid(instance: dict[str, Any]) -> Grid:
    grid = _required_mapping(instance, "grid")
    days = grid.get("days")
    blocks = grid.get("time_blocks")
    if not isinstance(days, list) or not days:
        raise ContractError("'grid.days' debe contener al menos un día")
    if any(not isinstance(day, str) or not day for day in days):
        raise ContractError("Todos los identificadores de 'grid.days' deben ser strings no vacíos")
    if len(days) != len(set(days)):
        raise ContractError("Los identificadores de días deben ser únicos")

    if not isinstance(blocks, list) or not blocks:
        raise ContractError("'grid.time_blocks' debe contener al menos un bloque")
    parsed_blocks: list[TimeBlock] = []
    block_ids: set[str] = set()
    for raw in blocks:
        if not isinstance(raw, dict):
            raise ContractError("Cada bloque horario debe ser un objeto JSON")
        block_id = _required_id(raw, "id")
        start = raw.get("start")
        end = raw.get("end")
        if not isinstance(start, str) or not isinstance(end, str):
            raise ContractError(f"Bloque {block_id}: 'start' y 'end' deben ser strings")
        if start >= end:
            raise ContractError(f"Bloque {block_id}: 'start' debe ser anterior a 'end'")
        if block_id in block_ids:
            raise ContractError("Los identificadores de bloques deben ser únicos")
        block_ids.add(block_id)
        parsed_blocks.append(TimeBlock(block_id, start, end))
    return Grid(tuple(days), tuple(parsed_blocks))


def parse_instance(instance: dict[str, Any]) -> tuple[Grid, list[Student], list[Teacher], list[Room], list[Section], list[Session], list[Enrollment], list[TeacherAvailability]]:
    if not isinstance(instance, dict):
        raise ContractError("La instancia debe ser un objeto JSON")
    if instance.get("schema_version") not in ("0.1", "1.0"):
        raise ContractError("'schema_version' debe ser '0.1' o '1.0'")
    if not isinstance(instance.get("metadata"), dict):
        raise ContractError("'metadata' debe ser un objeto JSON")

    grid = parse_grid(instance)

    students: list[Student] = []
    for raw in _required_list(instance, "students"):
        if not isinstance(raw, dict):
            raise ContractError("Cada estudiante debe ser un objeto JSON")
        students.append(Student(_required_id(raw, "id")))

    teachers: list[Teacher] = []
    for raw in _required_list(instance, "teachers"):
        if not isinstance(raw, dict):
            raise ContractError("Cada docente debe ser un objeto JSON")
        teachers.append(Teacher(_required_id(raw, "id")))

    rooms: list[Room] = []
    for raw in _required_list(instance, "rooms"):
        if not isinstance(raw, dict):
            raise ContractError("Cada sala debe ser un objeto JSON")
        capacity = raw.get("capacity")
        if not isinstance(capacity, int) or isinstance(capacity, bool) or capacity <= 0:
            raise ContractError(f"Sala {_required_id(raw, 'id')}: 'capacity' debe ser un entero positivo")
        rooms.append(Room(_required_id(raw, "id"), capacity))

    sections: list[Section] = []
    for raw in _required_list(instance, "sections"):
        if not isinstance(raw, dict):
            raise ContractError("Cada sección debe ser un objeto JSON")
        section_id = _required_id(raw, "id")
        teacher_id = _required_id(raw, "teacher_id")
        capacity = raw.get("capacity")
        if not isinstance(capacity, int) or isinstance(capacity, bool) or capacity <= 0:
            raise ContractError(f"Sección {section_id}: 'capacity' debe ser un entero positivo")
        enrolled_count = raw.get("enrolled_count")
        if enrolled_count is not None and (
            not isinstance(enrolled_count, int) or isinstance(enrolled_count, bool) or enrolled_count < 0
        ):
            raise ContractError(f"Sección {section_id}: 'enrolled_count' debe ser un entero no negativo")
        sections.append(Section(section_id, teacher_id, capacity, enrolled_count))

    sessions: list[Session] = []
    for raw in _required_list(instance, "sessions"):
        if not isinstance(raw, dict):
            raise ContractError("Cada sesión debe ser un objeto JSON")
        session_id = _required_id(raw, "id")
        section_id = _required_id(raw, "section_id")
        session_number = raw.get("session_number")
        if not isinstance(session_number, int) or isinstance(session_number, bool) or session_number <= 0:
            raise ContractError(f"Sesión {session_id}: 'session_number' debe ser un entero positivo")
        sessions.append(Session(session_id, section_id, session_number,))

    enrollments: list[Enrollment] = []
    seen_enrollment_pairs: set[tuple[str, str]] = set()
    for raw in _required_list(instance, "enrollments"):
        if not isinstance(raw, dict):
            raise ContractError("Cada inscripción debe ser un objeto JSON")
        student_id = _required_id(raw, "student_id")
        section_id = _required_id(raw, "section_id")
        pair = (student_id, section_id)
        if pair in seen_enrollment_pairs:
            raise ContractError(f"Inscripción duplicada: {student_id}/{section_id}")
        seen_enrollment_pairs.add(pair)
        enrollments.append(Enrollment(student_id, section_id))

    availability: list[TeacherAvailability] = []
    seen_availability: set[tuple[str, str, str]] = set()
    for raw in _required_list(instance, "teacher_availability"):
        if not isinstance(raw, dict):
            raise ContractError("Cada disponibilidad debe ser un objeto JSON")
        teacher_id = _required_id(raw, "teacher_id")
        day = _required_id(raw, "day")
        block_id = _required_id(raw, "block_id")
        item = (teacher_id, day, block_id)
        if item in seen_availability:
            raise ContractError(f"Disponibilidad duplicada: {teacher_id}/{day}/{block_id}")
        seen_availability.add(item)
        availability.append(TeacherAvailability(*item))

    return grid, students, teachers, rooms, sections, sessions, enrollments, availability


def parse_solution(solution: dict[str, Any]) -> list[Assignment]:
    if not isinstance(solution, dict):
        raise ContractError("La solución debe ser un objeto JSON")
    if solution.get("solution_version") not in ("0.1", "1.0"):
        raise ContractError("'solution_version' debe ser '0.1' o '1.0'")

    assignments: list[Assignment] = []
    for raw in _required_list(solution, "assignments"):
        if not isinstance(raw, dict):
            raise ContractError("Cada asignación debe ser un objeto JSON")
        assignments.append(Assignment(
            session_id=_required_id(raw, "session_id"),
            section_id=_required_id(raw, "section_id"),
            teacher_id=_required_id(raw, "teacher_id"),
            day=_required_id(raw, "day"),
            block_id=_required_id(raw, "block_id"),
            room_id=_required_id(raw, "room_id"),
        ))
    return assignments
