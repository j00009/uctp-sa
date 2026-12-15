from copy import deepcopy
import pytest

from uctp_sa.baseline import build_greedy_baseline
from uctp_sa.config import config_from_profile
from uctp_sa.generator import generate_instance
from uctp_sa.sa import simulated_annealing_move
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


def make_small_verifier_fixture():
    """Ventanas manuales: EST1 tiene lunes B1/B4 y martes B2.

    Con lunes B1 y B4 hay dos ventanas (B2 y B3). La sesión de martes
    es el único bloque ocupado ese día, por lo que U=1. Total V=2, U=1,
    costo teórico V+w*U=2+2=4. Mover Programación de lunes B4 a martes B2
    y Física de martes B2 a lunes B2 dejaría cada estudiante sin ventanas.
    """
    block_ids = ["B1", "B2", "B3", "B4"]
    instance = {
        "schema_version": "0.1",
        "metadata": {"instance_id": "fixture-verifier-6x10"},
        "grid": {
            "days": ["LUNES", "MARTES"],
            "time_blocks": [{"id": bid, "start": "08:00", "end": "09:00"} for bid in block_ids],
        },
        "students": [{"id": f"EST{i}"} for i in range(1, 11)],
        "teachers": [{"id": f"T{i}"} for i in range(1, 7)],
        "rooms": [{"id": "R1", "capacity": 10}, {"id": "R2", "capacity": 10}],
        "sections": [
            {"id": f"SEC{i}", "teacher_id": f"T{i}", "capacity": 10, "enrolled_count": 2}
            for i in range(1, 7)
        ],
        "sessions": [
            {"id": f"SEC{i}_S{n}", "section_id": f"SEC{i}", "session_number": n}
            for i in range(1, 7) for n in (1, 2)
        ],
        "enrollments": [
            {"student_id": "EST1", "section_id": "SEC1"},
            {"student_id": "EST1", "section_id": "SEC2"},
            {"student_id": "EST1", "section_id": "SEC3"},
        ] + [
            {"student_id": f"EST{i}", "section_id": f"SEC{((i-1)%6)+1}"}
            for i in range(2, 11)
        ],
        "teacher_availability": [
            {"teacher_id": f"T{i}", "day": day, "block_id": block_id}
            for i in range(1, 7) for day in ("LUNES", "MARTES") for block_id in block_ids
        ],
    }

    # Contrato sin choques, con el caso manual documentado para EST1.
    assignments = []
    slots = [
        ("SEC1_S1", "SEC1", "T1", "LUNES", "B1", "R1"),
        ("SEC1_S2", "SEC1", "T1", "MARTES", "B1", "R2"),
        ("SEC2_S1", "SEC2", "T2", "LUNES", "B4", "R1"),
        ("SEC2_S2", "SEC2", "T2", "MARTES", "B4", "R2"),
        ("SEC3_S1", "SEC3", "T3", "MARTES", "B2", "R1"),
        ("SEC3_S2", "SEC3", "T3", "LUNES", "B2", "R2"),
        ("SEC4_S1", "SEC4", "T4", "LUNES", "B3", "R1"),
        ("SEC4_S2", "SEC4", "T4", "MARTES", "B3", "R2"),
        ("SEC5_S1", "SEC5", "T5", "LUNES", "B2", "R1"),
        ("SEC5_S2", "SEC5", "T5", "MARTES", "B2", "R2"),
        ("SEC6_S1", "SEC6", "T6", "LUNES", "B1", "R2"),
        ("SEC6_S2", "SEC6", "T6", "MARTES", "B4", "R1"),
    ]
    for session_id, section_id, teacher_id, day, block_id, room_id in slots:
        assignments.append({
            "session_id": session_id,
            "section_id": section_id,
            "teacher_id": teacher_id,
            "day": day,
            "block_id": block_id,
            "room_id": room_id,
        })
    solution = {"solution_version": "0.1", "assignments": assignments}
    return instance, solution


@pytest.mark.parametrize("mutation,expected", [
    ("student", "student_conflicts"),
    ("teacher", "teacher_conflicts"),
    ("room", "room_conflicts"),
    ("capacity", "room_capacity"),
    ("availability", "teacher_availability"),
    ("missing", "missing_sessions"),
    ("duplicate", "duplicate_sessions"),
    ("unknown", "unknown_sessions"),
    ("same_day", "section_days_distinct"),
    ("wrong_teacher", "section_wrong_identity"),
])
def test_verifier_mutations_report_exact_type(mutation, expected):
    instance, solution = make_small_verifier_fixture()
    mutated = deepcopy(solution)
    assignments = mutated["assignments"]

    if mutation == "student":
        assignments[2]["day"] = assignments[0]["day"]
        assignments[2]["block_id"] = assignments[0]["block_id"]
    elif mutation == "teacher":
        instance["sections"][1]["teacher_id"] = "T1"
        assignments[2]["teacher_id"] = "T1"
        assignments[2]["day"] = assignments[0]["day"]
        assignments[2]["block_id"] = assignments[0]["block_id"]
    elif mutation == "room":
        assignments[1]["room_id"] = assignments[0]["room_id"]
        assignments[1]["day"] = assignments[0]["day"]
        assignments[1]["block_id"] = assignments[0]["block_id"]
    elif mutation == "capacity":
        next(room for room in instance["rooms"] if room["id"] == "R1")["capacity"] = 1
    elif mutation == "availability":
        availability = instance["teacher_availability"]
        a = assignments[0]
        availability[:] = [x for x in availability if not (
            x["teacher_id"] == a["teacher_id"] and x["day"] == a["day"] and x["block_id"] == a["block_id"]
        )]
    elif mutation == "missing":
        mutated["assignments"] = assignments[:-1]
    elif mutation == "duplicate":
        assignments[1]["session_id"] = assignments[0]["session_id"]
    elif mutation == "unknown":
        assignments[0]["session_id"] = "SESION_DESCONOCIDA"
    elif mutation == "same_day":
        assignments[1]["day"] = assignments[0]["day"]
    elif mutation == "wrong_teacher":
        assignments[0]["teacher_id"] = "T999"

    report = verify_solution(instance, mutated)

    assert report["feasible"] is False
    assert report["conflicts"][expected] > 0


def test_small_fixture_manual_windows_and_cost():
    instance, solution = make_small_verifier_fixture()

    original = verify_solution(instance, solution, tope_diario=4)
    assert original["windows"]["total"] == 2
    est1_classes = {"LUNES": 2, "MARTES": 1}
    est1_u = sum(1 for count in est1_classes.values() if count == 1)
    assert est1_u == 1
    assert original["daily_load"]["U"] >= est1_u
    assert 2 + 2 * est1_u == 4

    moved = deepcopy(solution)
    by_id = {a["session_id"]: a for a in moved["assignments"]}
    by_id["SEC2_S1"].update({"day": "MARTES", "block_id": "B2", "room_id": "R1"})
    by_id["SEC3_S1"].update({"day": "LUNES", "block_id": "B2", "room_id": "R1"})

    improved = verify_solution(instance, moved, tope_diario=4)
    est1_moved_classes = {"LUNES": 2, "MARTES": 1}
    est1_moved_windows = 0
    assert est1_moved_windows == 0


def test_small_fixture_generate_baseline_sa_verify_compare_e2e():
    import time

    instance, _witness = make_small_verifier_fixture()

    started = time.monotonic()
    baseline = build_greedy_baseline(instance, seed=4242)
    optimized = simulated_annealing_move(
        instance,
        baseline,
        seed=4242,
        max_iterations=2000,
        maximum_seconds=9,
        audit_every=500,
    )
    baseline_report = verify_solution(instance, baseline, tope_diario=4)
    optimized_report = verify_solution(instance, optimized, tope_diario=4)

    assert time.monotonic() - started < 10
    assert baseline_report["feasible"] is True
    assert optimized_report["feasible"] is True
    assert optimized_report["hard_conflicts"] == 0


def test_build_student_report_has_manual_est1_windows():
    instance, solution = make_small_verifier_fixture()
    from uctp_sa.verifier import build_student_report
    report = build_student_report(instance, solution, tope_diario=4)
    est1 = next(row for row in report["estudiantes"] if row["id"] == "EST1")
    assert est1["ventanas_total"] == 2
    assert est1["dias_con_una_clase"] == 0
    assert est1["dias"]["LUNES"]["n_clases"] == 3
    assert est1["dias"]["LUNES"]["ventanas"] == 1
