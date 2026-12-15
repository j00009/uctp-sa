from uctp_sa.config import GeneratorConfig, config_from_profile
from uctp_sa.domain import ContractError, parse_instance, parse_solution
from uctp_sa.generator import generate_instance
from uctp_sa.validation import validate_instance, validate_solution


def test_generated_documents_follow_stable_contract():
    instance, solution = generate_instance(config_from_profile("low", seed=1001))

    parse_instance(instance)
    parse_solution(solution)
    assert instance["schema_version"] == "1.0"
    assert solution["solution_version"] == "1.0"
    assert validate_instance(instance) == []
    assert validate_solution(instance, solution) == []


def test_contract_rejects_duplicate_enrollment_and_availability():
    instance, solution = generate_instance(GeneratorConfig(
        sections=6,
        students=20,
        teachers=3,
        rooms=4,
        sessions_per_section=2,
        days=["LUNES", "MARTES", "MIERCOLES"],
        time_blocks=[
            {"id": "A", "start": "08:00", "end": "09:30"},
            {"id": "B", "start": "09:45", "end": "11:15"},
        ],
        seed=42,
    ).normalized())

    instance["enrollments"].append(dict(instance["enrollments"][0]))
    assert "Inscripción duplicada" in " ".join(validate_instance(instance))
    instance["enrollments"].pop()
    availability = dict(instance["teacher_availability"][0])
    instance["teacher_availability"].append(availability)
    assert "Disponibilidad duplicada" in " ".join(validate_instance(instance))


def test_contract_rejects_wrong_solution_version():
    instance, _ = generate_instance(config_from_profile("low", seed=1001))
    errors = validate_solution(instance, {"solution_version": "9.9", "assignments": []})
    assert "solution_version" in " ".join(errors)
