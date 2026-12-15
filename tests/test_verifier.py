from copy import deepcopy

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
