from copy import deepcopy
import pytest

from uctp_sa.config import config_from_profile
from uctp_sa.generator import generate_instance
from uctp_sa.verifier import verify_solution


def test_witness_is_independently_verified_as_feasible():
    instance, solution = generate_instance(config_from_profile("low", seed=1001))
    report = verify_solution(instance, solution)

    assert report["feasible"] is True
    assert report["hard_conflicts"] == 0
    assert report["conflicts"]["student_conflicts"] == 0
    assert report["conflicts"]["teacher_conflicts"] == 0
    assert report["conflicts"]["room_conflicts"] == 0


def test_verifier_detects_duplicate_session_and_missing_session():
    instance, solution = generate_instance(config_from_profile("low", seed=1002))
    mutated = deepcopy(solution)
    mutated["assignments"][1] = dict(mutated["assignments"][0])

    report = verify_solution(instance, mutated)

    assert report["feasible"] is False
    assert report["conflicts"]["duplicate_sessions"] >= 1
    assert report["conflicts"]["missing_sessions"] >= 1


def test_verifier_detects_availability_and_room_capacity_violations():
    instance, solution = generate_instance(config_from_profile("low", seed=1003))
    mutated = deepcopy(solution)

    assignment = mutated["assignments"][0]
    section_id = assignment["section_id"]
    section = next(s for s in instance["sections"] if s["id"] == section_id)
    teacher_id = section["teacher_id"]
    allowed = {
        (x["day"], x["block_id"])
        for x in instance["teacher_availability"]
        if x["teacher_id"] == teacher_id
    }
    for day in instance["grid"]["days"]:
        for block in instance["grid"]["time_blocks"]:
            if (day, block["id"]) not in allowed:
                assignment["day"] = day
                assignment["block_id"] = block["id"]
                break
        else:
            continue
        break

    report = verify_solution(instance, mutated)

    assert report["feasible"] is False
    assert report["conflicts"]["teacher_availability"] >= 1


@pytest.mark.parametrize("classes,expected_e", [(4, 0), (5, 1), (6, 2)])
def test_daily_overload_e_examples(classes, expected_e):
    block_ids = [f"B{i}" for i in range(1, 7)]
    instance = {
        "schema_version": "0.1",
        "metadata": {"instance_id": "fixture-e"},
        "grid": {
            "days": ["LUNES"],
            "time_blocks": [{"id": bid, "start": "08:00", "end": "09:00"} for bid in block_ids],
        },
        "students": [{"id": "EST1"}],
        "teachers": [{"id": "T1"}],
        "rooms": [{"id": "R1", "capacity": 100}],
        "sections": [{"id": "SEC1", "teacher_id": "T1", "capacity": 10, "enrolled_count": 1}],
        "sessions": [{"id": f"SEC1_S{i}", "section_id": "SEC1", "session_number": i} for i in range(1, classes + 1)],
        "enrollments": [{"student_id": "EST1", "section_id": "SEC1"}],
        "teacher_availability": [{"teacher_id": "T1", "day": "LUNES", "block_id": bid} for bid in block_ids],
    }
    solution = {
        "solution_version": "0.1",
        "assignments": [
            {"session_id": f"SEC1_S{i}", "section_id": "SEC1", "teacher_id": "T1", "day": "LUNES", "block_id": block_ids[i - 1], "room_id": "R1"}
            for i in range(1, classes + 1)
        ],
    }
    report = verify_solution(instance, solution, tope_diario=4)
    assert report["E"] == expected_e
    assert report["daily_load"]["E"] == expected_e
    assert report["maximum_classes"] == classes
    assert report["histogram"]["5+"] == (1 if classes >= 5 else 0)
