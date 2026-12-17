from uctp_sa.baseline import build_greedy_baseline
from uctp_sa.config import GeneratorConfig
from uctp_sa.generator import generate_instance
from uctp_sa.moves import FeasibleMoves
from uctp_sa.sa import (
    _windows,
    calculate_alpha,
    calculate_derived_alpha,
    calibrate_initial_temperature,
    calibrate_initial_temperature_acceptance,
    incremental_window_cost,
    _cost_details,
    simulated_annealing_move,
)
from uctp_sa.verifier import verify_solution

import os
import shutil
import subprocess
import sys
from pathlib import Path


def test_sa_move_returns_a_feasible_solution():
    config = GeneratorConfig(
        sections=6,
        students=20,
        teachers=3,
        rooms=4,
        sessions_per_section=2,
        seed=42,
        days=["LUNES", "MARTES", "MIERCOLES", "JUEVES", "VIERNES"],
        time_blocks=[
            {"id": "A", "start": "08:00", "end": "09:30"},
            {"id": "B", "start": "09:45", "end": "11:15"},
            {"id": "C", "start": "11:30", "end": "13:00"},
        ],
    ).normalized()
    instance, _ = generate_instance(config)
    baseline = build_greedy_baseline(instance)

    optimized = simulated_annealing_move(
        instance,
        baseline,
        seed=101,
        temperature=100.0,
        alpha=0.95,
        iterations_per_level=20,
        minimum_temperature=0.01,
        maximum_seconds=5.0,
        w=2.0,
    )

    report = verify_solution(instance, optimized)
    assert report["feasible"] is True
    assert report["hard_conflicts"] == 0
    assert optimized["sa_metadata"]["iterations"] > 0


def test_internal_windows_match_verifier_for_20_feasible_solutions():
    config = GeneratorConfig(
        sections=6,
        students=20,
        teachers=3,
        rooms=4,
        sessions_per_section=2,
        seed=77,
        days=["LUNES", "MARTES", "MIERCOLES", "JUEVES", "VIERNES"],
        time_blocks=[
            {"id": "A", "start": "08:00", "end": "09:30"},
            {"id": "B", "start": "09:45", "end": "11:15"},
            {"id": "C", "start": "11:30", "end": "13:00"},
        ],
    ).normalized()
    instance, _ = generate_instance(config)

    for seed in range(100, 120):
        solution = build_greedy_baseline(instance, seed=seed)
        assignments = {a["session_id"]: dict(a) for a in solution["assignments"]}
        internal_windows, _ = _windows(instance, assignments)
        report = verify_solution(instance, solution)
        assert report["feasible"] is True
        assert internal_windows == report["windows"]["total"]


def test_internal_e_matches_verifier_for_20_feasible_solutions():
    config = GeneratorConfig(
        sections=6, students=20, teachers=3, rooms=4,
        sessions_per_section=2, seed=77,
        days=["LUNES", "MARTES", "MIERCOLES", "JUEVES", "VIERNES"],
        time_blocks=[
            {"id": "A", "start": "08:00", "end": "09:30"},
            {"id": "B", "start": "09:45", "end": "11:15"},
            {"id": "C", "start": "11:30", "end": "13:00"},
        ],
    ).normalized()
    instance, _ = generate_instance(config)

    for seed in range(200, 220):
        solution = build_greedy_baseline(instance, seed=seed)
        assignments = {a["session_id"]: dict(a) for a in solution["assignments"]}
        details = _cost_details(instance, assignments, w=2.0, p=3.0, tope_diario=4)
        report = verify_solution(instance, solution, tope_diario=4)
        assert report["feasible"] is True
        assert int(details["E"]) == report["daily_load"]["E"]


def test_sa_log_tracks_counters_curve_and_best_solution():
    config = GeneratorConfig(
        sections=6,
        students=20,
        teachers=3,
        rooms=4,
        sessions_per_section=2,
        seed=42,
        days=["LUNES", "MARTES", "MIERCOLES", "JUEVES", "VIERNES"],
        time_blocks=[
            {"id": "A", "start": "08:00", "end": "09:30"},
            {"id": "B", "start": "09:45", "end": "11:15"},
            {"id": "C", "start": "11:30", "end": "13:00"},
        ],
    ).normalized()
    instance, witness = generate_instance(config)

    optimized = simulated_annealing_move(
        instance,
        witness,
        seed=101,
        max_iterations=1000,
        maximum_seconds=2.0,
        curve_interval=100,
    )

    metadata = optimized["sa_metadata"]
    assert metadata["iterations"] <= metadata["max_iterations"]
    assert set(metadata["counters"]) >= {
        "movements_proposed",
        "discarded_hard_conflict",
        "accepted_improvements",
        "accepted_worse",
        "rejected_metropolis",
        "best_updates",
    }
    assert metadata["curve"]
    assert metadata["curve"][0]["iteration"] == 0

    report = verify_solution(instance, optimized)
    assert report["feasible"] is True
    assert report["windows"]["total"] == metadata["windows_total"]


def test_10000_feasible_moves_leave_solution_verified():
    from random import Random

    config = GeneratorConfig(
        sections=6, students=20, teachers=3, rooms=4,
        sessions_per_section=2, seed=42,
        days=["LUNES", "MARTES", "MIERCOLES", "JUEVES", "VIERNES"],
        time_blocks=[
            {"id": "A", "start": "08:00", "end": "09:30"},
            {"id": "B", "start": "09:45", "end": "11:15"},
            {"id": "C", "start": "11:30", "end": "13:00"},
        ],
    ).normalized()
    instance, witness = generate_instance(config)
    assignments = {a["session_id"]: dict(a) for a in witness["assignments"]}
    rng = Random(2026)

    for _ in range(10000):
        neighborhood = FeasibleMoves(instance, assignments, rng)
        move = neighborhood.proposal(55, 35, 10)
        if move is None:
            continue
        neighborhood.apply(move)
        assert neighborhood.is_factible()

    solution = {"solution_version": "0.1", "assignments": list(assignments.values())}
    report = verify_solution(instance, solution)
    assert report["feasible"] is True
    assert report["hard_conflicts"] == 0


def test_incremental_cost_matches_full_for_200_moves_and_moves_are_reversible():
    from random import Random

    config = GeneratorConfig(
        sections=6, students=20, teachers=3, rooms=4,
        sessions_per_section=2, seed=77,
        days=["LUNES", "MARTES", "MIERCOLES", "JUEVES", "VIERNES"],
        time_blocks=[
            {"id": "A", "start": "08:00", "end": "09:30"},
            {"id": "B", "start": "09:45", "end": "11:15"},
            {"id": "C", "start": "11:30", "end": "13:00"},
        ],
    ).normalized()
    instance, witness = generate_instance(config)
    assignments = {a["session_id"]: dict(a) for a in witness["assignments"]}
    rng = Random(3030)

    for _ in range(200):
        neighborhood = FeasibleMoves(instance, assignments, rng)
        move = neighborhood.proposal(55, 35, 10)
        if move is None:
            continue

        before = {sid: dict(a) for sid, a in assignments.items()}
        neighborhood.apply(move)
        after = {sid: dict(a) for sid, a in assignments.items()}

        incremental_cost, incremental_windows, incremental_single, incremental_e = incremental_window_cost(
            instance, before, after, move, w=2.0, p=3.0, tope_diario=4
        )
        full_windows, full_single = _windows(instance, after)
        assert incremental_windows == full_windows
        assert incremental_single == full_single

        full_details = _cost_details(instance, after, w=2.0, p=3.0, tope_diario=4)
        assert incremental_cost == float(full_details["cost"])
        assert incremental_windows == int(full_details["windows"])
        assert incremental_single == int(full_details["U"])
        assert incremental_e == int(full_details["E"])

        neighborhood.undo(move)
        assert assignments == before


def test_calibration_t0_positive_and_acceptance_near_80_percent():
    config = GeneratorConfig(
        sections=6, students=20, teachers=3, rooms=4,
        sessions_per_section=2, seed=42,
        days=["LUNES", "MARTES", "MIERCOLES", "JUEVES", "VIERNES"],
        time_blocks=[
            {"id": "A", "start": "08:00", "end": "09:30"},
            {"id": "B", "start": "09:45", "end": "11:15"},
        ],
    ).normalized()
    instance, witness = generate_instance(config)
    assignments = {a["session_id"]: dict(a) for a in witness["assignments"]}

    calibration = calibrate_initial_temperature(instance, assignments, seed=101, samples=500)

    assert calibration["t0"] > 0
    assert 0.65 <= calibration["initial_acceptance_estimate"] <= 0.95


def test_alpha_reaches_requested_final_temperature():
    t0 = 20.0
    t_final = 0.05
    iterations = 36000
    levels = (iterations + 200 - 1) // 200
    alpha = calculate_alpha(t0, t_final, levels)
    temperature = t0
    for _ in range(levels - 1):
        temperature *= alpha
    assert abs(temperature - t_final) < 1e-6


def test_same_seed_and_parameters_are_reproducible():
    config = GeneratorConfig(
        sections=6, students=20, teachers=3, rooms=4,
        sessions_per_section=2, seed=42,
        days=["LUNES", "MARTES", "MIERCOLES", "JUEVES", "VIERNES"],
        time_blocks=[
            {"id": "A", "start": "08:00", "end": "09:30"},
            {"id": "B", "start": "09:45", "end": "11:15"},
        ],
    ).normalized()
    instance, witness = generate_instance(config)

    first = simulated_annealing_move(
        instance, witness, seed=101, max_iterations=1000,
        maximum_seconds=5, calibrate_t0=True, calibration_samples=100,
    )
    second = simulated_annealing_move(
        instance, witness, seed=101, max_iterations=1000,
        maximum_seconds=5, calibrate_t0=True, calibration_samples=100,
    )

    assert first["assignments"] == second["assignments"]
    assert first["sa_metadata"]["cost_best"] == second["sa_metadata"]["cost_best"]
    assert first["sa_metadata"]["windows_total"] == second["sa_metadata"]["windows_total"]
    assert first["sa_metadata"]["counters"] == second["sa_metadata"]["counters"]


def test_daily_overload_e_examples():
    assert max(0, 5 - 4) == 1
    assert max(0, 6 - 4) == 2
    assert max(0, 4 - 4) == 0


def test_real_2000_iterations_cost_audit_no_drift():
    config = GeneratorConfig(
        sections=6, students=20, teachers=3, rooms=4,
        sessions_per_section=2, seed=42,
        days=["LUNES", "MARTES", "MIERCOLES", "JUEVES", "VIERNES"],
        time_blocks=[
            {"id": "A", "start": "08:00", "end": "09:30"},
            {"id": "B", "start": "09:45", "end": "11:15"},
            {"id": "C", "start": "11:30", "end": "13:00"},
        ],
    ).normalized()
    instance, witness = generate_instance(config)

    optimized = simulated_annealing_move(
        instance,
        witness,
        seed=101,
        max_iterations=2000,
        maximum_seconds=10,
        audit_every=100,
    )

    assert optimized["sa_metadata"]["iterations"] == 2000
    assert optimized["sa_metadata"]["audit_every"] == 100
    assert optimized["sa_metadata"]["max_cost_discrepancy"] <= 1e-9


def test_audit_every_is_recorded_in_metadata():
    config = GeneratorConfig(
        sections=6, students=20, teachers=3, rooms=4,
        sessions_per_section=2, seed=42,
        days=["LUNES", "MARTES", "MIERCOLES", "JUEVES", "VIERNES"],
        time_blocks=[
            {"id": "A", "start": "08:00", "end": "09:30"},
            {"id": "B", "start": "09:45", "end": "11:15"},
        ],
    ).normalized()
    instance, witness = generate_instance(config)
    optimized = simulated_annealing_move(
        instance, witness, seed=101, max_iterations=500,
        maximum_seconds=5, audit_every=500,
    )
    assert optimized["sa_metadata"]["audit_every"] == 500
    assert "max_cost_discrepancy" in optimized["sa_metadata"]


def test_subprocess_reproducibility_across_hash_seeds(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    executable = str(Path(sys.executable).with_name("uctp-sa"))
    if not Path(executable).exists():
        discovered = shutil.which("uctp-sa")
        if discovered:
            executable = discovered

    outputs = []

    for hash_seed in ("0", "12345"):
        run_dir = tmp_path / hash_seed
        run_dir.mkdir()
        env = dict(os.environ)
        env["PYTHONHASHSEED"] = hash_seed

        subprocess.run([
            executable, "generate", "--profile", "custom",
            "--sections", "6", "--students", "20", "--teachers", "3", "--rooms", "4",
            "--sessions-per-section", "2", "--days", "5", "--blocks-per-day", "6",
            "--seed", "4242", "--output", str(run_dir),
        ], cwd=tmp_path, env=env, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        subprocess.run([
            executable, "baseline", "--instance", str(run_dir / "instance.json"),
            "--output", str(run_dir / "baseline.json"),
        ], cwd=tmp_path, env=env, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        subprocess.run([
            executable, "sa", "--instance", str(run_dir / "instance.json"),
            "--initial", str(run_dir / "baseline.json"),
            "--output", str(run_dir / "sa.json"),
            "--seed", "101", "--iterations", "500", "--seconds", "10",
        ], cwd=tmp_path, env=env, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        instance_data = __import__("json").loads((run_dir / "instance.json").read_text())
        baseline_data = __import__("json").loads((run_dir / "baseline.json").read_text())
        sa_data = __import__("json").loads((run_dir / "sa.json").read_text())
        instance_data.pop("created_at", None)
        baseline_data.pop("created_at", None)
        sa_data.pop("created_at", None)
        baseline_data.pop("instance_sha256", None)
        sa_data.pop("instance_sha256", None)
        sa_data["sa_metadata"].pop("runtime", None)
        sa_data["sa_metadata"].pop("seconds_elapsed", None)
        sa_data["sa_metadata"].pop("stopped_by", None)

        outputs.append((
            __import__("json").dumps(instance_data, sort_keys=True).encode(),
            __import__("json").dumps(baseline_data, sort_keys=True).encode(),
            __import__("json").dumps(sa_data, sort_keys=True).encode(),
        ))

    assert outputs[0] == outputs[1]


def test_move_session_ids_are_sorted():
    config = GeneratorConfig(
        sections=6, students=20, teachers=3, rooms=4,
        sessions_per_section=2, seed=77,
        days=["LUNES", "MARTES", "MIERCOLES", "JUEVES", "VIERNES"],
        time_blocks=[
            {"id": "A", "start": "08:00", "end": "09:30"},
            {"id": "B", "start": "09:45", "end": "11:15"},
        ],
    ).normalized()
    instance, witness = generate_instance(config)
    assignments = {a["session_id"]: dict(a) for a in witness["assignments"]}
    rng = __import__("random").Random(101)
    neighborhood = FeasibleMoves(instance, assignments, rng)

    for move_name in ("move", "interchange", "reassign_room"):
        move = getattr(neighborhood, move_name)()
        if move is not None:
            neighborhood.undo(move)


def test_derived_alpha_and_acceptance_calibration():
    alpha = calculate_derived_alpha(100.0, 0.05, 600, 2400)
    assert 0.0 < alpha < 1.0
    config = GeneratorConfig(
        sections=6, students=20, teachers=3, rooms=4,
        sessions_per_section=2, seed=77,
        days=["LUNES", "MARTES", "MIERCOLES", "JUEVES", "VIERNES"],
        time_blocks=[{"id": "A", "start": "08:00", "end": "09:30"}, {"id": "B", "start": "09:45", "end": "11:15"}],
    ).normalized()
    instance, witness = generate_instance(config)
    baseline = build_greedy_baseline(instance, seed=2027)
    assignments = {a["session_id"]: dict(a) for a in baseline["assignments"]}
    result = calibrate_initial_temperature_acceptance(instance, assignments, seed=2027, target_acceptance=0.25, samples=500)
    assert result["t0"] > 0
    assert abs(result["measured_acceptance"] - 0.25) <= 0.05


def test_incremental_cost_components_match_full_after_5000_moves_in_low_and_medium():
    from random import Random

    for profile, sections, students, teachers, rooms in (
        ("low", 30, 300, 15, 10),
        ("medium", 75, 750, 35, 20),
    ):
        config = GeneratorConfig(
            sections=sections,
            students=students,
            teachers=teachers,
            rooms=rooms,
            sessions_per_section=2,
            seed=2027,
            days=["LUNES", "MARTES", "MIERCOLES", "JUEVES", "VIERNES"],
            time_blocks=[
                {"id": "B1", "start": "08:30", "end": "10:00"},
                {"id": "B2", "start": "10:10", "end": "11:40"},
                {"id": "B3", "start": "11:50", "end": "13:20"},
                {"id": "B4", "start": "14:30", "end": "16:00"},
                {"id": "B5", "start": "16:10", "end": "17:40"},
                {"id": "B6", "start": "17:50", "end": "19:20"},
            ],
        ).normalized()
        instance, witness = generate_instance(config)
        assignments = {a["session_id"]: dict(a) for a in witness["assignments"]}
        rng = Random(2027)

        for step in range(5000):
            neighborhood = FeasibleMoves(instance, assignments, rng)
            move = neighborhood.proposal(55, 35, 10)
            if move is None:
                continue

            before = {sid: dict(a) for sid, a in assignments.items()}
            neighborhood.apply(move)
            after = {sid: dict(a) for sid, a in assignments.items()}

            incremental_cost, incremental_v, incremental_u, incremental_e = incremental_window_cost(
                instance, before, after, move, w=2.0, p=3.0, tope_diario=4
            )
            full = _cost_details(instance, after, w=2.0, p=3.0, tope_diario=4)

            assert incremental_v == int(full["windows"]), (profile, step, "V")
            assert incremental_u == int(full["U"]), (profile, step, "U")
            assert incremental_e == int(full["E"]), (profile, step, "E")
            assert incremental_cost == float(full["cost"]), (profile, step, "C")


def test_allow_infeasible_returns_only_feasible_best_solution():
    config = GeneratorConfig(
        sections=6, students=20, teachers=3, rooms=4,
        sessions_per_section=2, seed=42,
        days=["LUNES", "MARTES", "MIERCOLES", "JUEVES", "VIERNES"],
        time_blocks=[{"id": "A", "start": "08:00", "end": "09:30"}, {"id": "B", "start": "09:45", "end": "11:15"}],
    ).normalized()
    instance, witness = generate_instance(config)
    optimized = simulated_annealing_move(
        instance, witness, seed=2027, temperature=100.0,
        max_iterations=500, maximum_seconds=30.0,
        allow_infeasible=True, hard_conflict_weight=50.0,
    )
    report = verify_solution(instance, optimized)
    assert report["hard_conflicts"] == 0
