from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


SCHEMA_VERSION = "1.0"


def utc_timestamp(value: str) -> str:
    if not isinstance(value, str) or not value.endswith("Z"):
        raise ValueError("created_at debe ser una fecha ISO 8601 UTC terminada en Z")
    return value


class ContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    schema_version: Literal["1.0"] = SCHEMA_VERSION
    generated_by: str
    created_at: str

    @field_validator("created_at")
    @classmethod
    def validate_created_at(cls, value: str) -> str:
        return utc_timestamp(value)


class TimeBlock(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str
    start: str
    end: str


class Grid(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    days: list[str]
    time_blocks: list[TimeBlock]


class Student(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str


class Teacher(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str


class Room(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str
    capacity: int


class Section(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str
    teacher_id: str
    capacity: int
    enrolled_count: int | None = None


class Session(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str
    section_id: str
    session_number: int


class Enrollment(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    student_id: str
    section_id: str


class TeacherAvailability(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    teacher_id: str
    day: str
    block_id: str


class InstanceMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    instance_id: str
    seed: int
    generator_version: str
    availability_fallback_used: bool


class Instancia(ContractModel):
    metadata: InstanceMetadata
    grid: Grid
    students: list[Student]
    teachers: list[Teacher]
    rooms: list[Room]
    sections: list[Section]
    sessions: list[Session]
    enrollments: list[Enrollment]
    teacher_availability: list[TeacherAvailability]


class Assignment(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    session_id: str
    section_id: str
    teacher_id: str
    day: str
    block_id: str
    room_id: str


class Solucion(ContractModel):
    solution_version: Literal["1.0"] = "1.0"
    instance_id: str
    instance_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    assignments: list[Assignment]
    sa_metadata: dict[str, Any] | None = None


class ReportWindows(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    total: int
    daily_average_per_student: float
    students_with_one_block_on_at_least_one_day: int


class ReportDailyLoad(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    tope_diario: int
    E: int
    U: int
    maximum_classes_per_student_day: int
    maximum_classes_global: int
    maximum_classes_by_student: dict[str, int]
    histogram_student_day: dict[str, int]


class ReporteVerificador(ContractModel):
    report_version: Literal["1.0"] = "1.0"
    feasible: bool
    hard_conflicts: int
    conflicts: dict[str, int]
    windows: ReportWindows
    issues: list[str]
    E: int
    U: int
    maximum_classes: int
    histogram: dict[str, int]
    daily_load: ReportDailyLoad


class StudentDay(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    bloques_ocupados: list[dict[str, str]]
    n_clases: int
    ventanas: int


class StudentReport(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str
    ventanas_total: int
    dias_con_una_clase: int
    exceso_sobre_tope: int
    max_clases_dia: int
    dias: dict[str, StudentDay]


class ReporteEstudiantes(ContractModel):
    estudiantes: list[StudentReport]


class Bitacora(ContractModel):
    git_commit: str
    git_dirty: bool
    package_version: str
    python_version: str
    effective_parameters: dict[str, Any]
    seed: int
    instance_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class Comparacion(ContractModel):
    comparison_version: Literal["1.0"] = "1.0"
    baseline: dict[str, Any]
    optimized: dict[str, Any]
    comparison: dict[str, Any]


class ResumenExperimento(ContractModel):
    profile: str
    seeds: list[int]
    iterations: int
    official_baseline_explanation: str
    official_baseline_values: list[int]
    rows: list[dict[str, Any]]
    statistics: dict[str, Any]
    best_configuration: str
    verdict_10_percent: bool
    seeds_below_10_percent: dict[str, list[int]]
    diagnosis: dict[str, Any] | None
    wilcoxon: dict[str, Any]


class EstadoProgreso(ContractModel):
    state: Literal["queued", "running", "finished", "cancelled", "failed"]
    iteration: int
    total_iteraciones: int
    costo_actual: float
    mejor_costo: float
    temperatura: float
    segundos_transcurridos: float
    updated_at: str
