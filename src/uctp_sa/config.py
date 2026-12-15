from __future__ import annotations
from dataclasses import dataclass
from typing import Any
import json
from pathlib import Path

PROFILES = {
    "low": {"sections": 30, "students": 300, "teachers": 15, "rooms": 10},
    "medium": {"sections": 75, "students": 750, "teachers": 35, "rooms": 20},
    "high": {"sections": 120, "students": 1200, "teachers": 55, "rooms": 30},
}

DEFAULT_DAYS = ["LUNES", "MARTES", "MIERCOLES", "JUEVES", "VIERNES"]
DEFAULT_BLOCKS = [
    {"id": "B1", "start": "08:30", "end": "10:00"},
    {"id": "B2", "start": "10:10", "end": "11:40"},
    {"id": "B3", "start": "11:50", "end": "13:20"},
    {"id": "B4", "start": "14:30", "end": "16:00"},
    {"id": "B5", "start": "16:10", "end": "17:40"},
    {"id": "B6", "start": "17:50", "end": "19:20"},
]

@dataclass
class GeneratorConfig:
    sections: int = 30
    students: int = 300
    teachers: int = 15
    rooms: int = 10
    sessions_per_section: int = 2
    seed: int = 1001
    student_enrollments_min: int = 2
    student_enrollments_max: int = 5
    teacher_availability_ratio: float = 0.85
    days: list[str] | None = None
    time_blocks: list[dict[str, str]] | None = None

    def normalized(self) -> "GeneratorConfig":
        self.days = list(self.days or DEFAULT_DAYS)
        self.time_blocks = [dict(x) for x in (self.time_blocks or DEFAULT_BLOCKS)]
        self.validate()
        return self

    def validate(self) -> None:
        for name in ("sections", "students", "teachers", "rooms", "sessions_per_section"):
            if getattr(self, name) <= 0:
                raise ValueError(f"{name} debe ser mayor que cero")
        if self.teachers > self.sections:
            # Es válido, pero no suele ser una configuración necesaria.
            pass
        if self.student_enrollments_min < 1:
            raise ValueError("student_enrollments_min debe ser al menos 1")
        if self.student_enrollments_max < self.student_enrollments_min:
            raise ValueError("student_enrollments_max no puede ser menor que el mínimo")
        if not 0 < self.teacher_availability_ratio <= 1:
            raise ValueError("teacher_availability_ratio debe estar en (0, 1]")
        if len(self.days or []) < self.sessions_per_section:
            raise ValueError("Se necesitan al menos tantos días como sesiones por sección")
        if not self.time_blocks:
            raise ValueError("La grilla debe contener al menos un bloque")
        ids = [b["id"] for b in self.time_blocks]
        if len(ids) != len(set(ids)):
            raise ValueError("Los identificadores de bloques deben ser únicos")
        for block in self.time_blocks:
            if block["start"] >= block["end"]:
                raise ValueError(f"Bloque inválido: {block}")

def load_grid(path: str | Path) -> tuple[list[str], list[dict[str, str]]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data["days"], data["time_blocks"]

def config_from_profile(profile: str, **overrides: Any) -> GeneratorConfig:
    if profile not in PROFILES:
        raise ValueError(f"Perfil desconocido: {profile}. Opciones: {', '.join(PROFILES)}")
    values = {**PROFILES[profile], **overrides}
    return GeneratorConfig(**values).normalized()

@dataclass(frozen=True)
class OptimizationConfig:
    w: float = 2.0
    p: float = 3.0
    tope_diario: int = 4
    final_temperature: float = 0.05
    proportional_l_k: int = 50
    move_move: int = 55
    move_interchange: int = 35
    move_room: int = 10
    audit_every: int = 0


DEFAULT_OPTIMIZATION = OptimizationConfig()


def optimization_config(overrides: dict[str, Any] | None = None) -> OptimizationConfig:
    values = {
        "w": DEFAULT_OPTIMIZATION.w,
        "p": DEFAULT_OPTIMIZATION.p,
        "tope_diario": DEFAULT_OPTIMIZATION.tope_diario,
        "final_temperature": DEFAULT_OPTIMIZATION.final_temperature,
        "proportional_l_k": DEFAULT_OPTIMIZATION.proportional_l_k,
        "move_move": DEFAULT_OPTIMIZATION.move_move,
        "move_interchange": DEFAULT_OPTIMIZATION.move_interchange,
        "move_room": DEFAULT_OPTIMIZATION.move_room,
        "audit_every": DEFAULT_OPTIMIZATION.audit_every,
    }
    if overrides:
        values.update(overrides)
    cfg = OptimizationConfig(**values)
    if cfg.w < 0 or cfg.p < 0:
        raise ValueError("w y p deben ser no negativos")
    if cfg.tope_diario < 1:
        raise ValueError("tope_diario debe ser al menos 1")
    if not 0.05 <= cfg.final_temperature <= 0.2:
        raise ValueError("final_temperature debe estar entre 0.05 y 0.2")
    if cfg.proportional_l_k < 1:
        raise ValueError("proportional_l_k debe ser al menos 1")
    if cfg.audit_every < 0:
        raise ValueError("audit_every no puede ser negativo")
    if cfg.move_move + cfg.move_interchange + cfg.move_room <= 0:
        raise ValueError("Las proporciones de movimientos deben sumar al menos 1")
    return cfg
