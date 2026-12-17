from __future__ import annotations

import math
import time
from random import Random
from typing import Any

from .moves import FeasibleMoves, Move, daily_overload_metrics
from .config import optimization_config
from .contracts.io import add_solution_identity


class SAError(RuntimeError):
    pass


def _windows(instance: dict[str, Any], assignments: dict[str, dict[str, str]]) -> tuple[int, int]:
    block_ids = [b["id"] for b in instance["grid"]["time_blocks"]]
    block_order = {bid: index for index, bid in enumerate(block_ids)}
    days = instance["grid"]["days"]

    section_students: dict[str, list[str]] = {}
    for section in instance["sections"]:
        section_students[section["id"]] = []
    for enrollment in instance["enrollments"]:
        section_students.setdefault(enrollment["section_id"], []).append(enrollment["student_id"])

    occupied: dict[str, dict[str, set[str]]] = {
        student["id"]: {day: set() for day in days}
        for student in instance["students"]
    }
    for assignment in assignments.values():
        for student_id in section_students.get(assignment["section_id"], []):
            occupied[student_id][assignment["day"]].add(assignment["block_id"])

    total_windows = 0
    single_class_days = 0
    for student_schedule in occupied.values():
        for day_occupied in student_schedule.values():
            if len(day_occupied) == 1:
                single_class_days += 1
            if len(day_occupied) < 2:
                continue
            indices = [block_order[x] for x in day_occupied]
            for index in range(min(indices), max(indices) + 1):
                if block_ids[index] not in day_occupied:
                    total_windows += 1
    return total_windows, single_class_days


def _assignment_conflicts(instance: dict[str, Any], assignments: dict[str, dict[str, str]]) -> int:
    sections = {s["id"]: s for s in instance["sections"]}
    rooms = {r["id"]: r for r in instance["rooms"]}
    availability = {
        (x["teacher_id"], x["day"], x["block_id"])
        for x in instance["teacher_availability"]
    }
    section_students: dict[str, list[str]] = {}
    for section in instance["sections"]:
        section_students[section["id"]] = []
    for enrollment in instance["enrollments"]:
        section_students.setdefault(enrollment["section_id"], []).append(enrollment["student_id"])

    teacher_slots: set[tuple[str, str, str]] = set()
    room_slots: set[tuple[str, str, str]] = set()
    student_slots: set[tuple[str, str, str]] = set()
    section_days: dict[str, set[str]] = {}
    conflicts = 0

    for assignment in assignments.values():
        section = sections[assignment["section_id"]]
        teacher_id = section["teacher_id"]
        day = assignment["day"]
        block_id = assignment["block_id"]
        room_id = assignment["room_id"]

        if (teacher_id, day, block_id) not in availability:
            conflicts += 1
        if (teacher_id, day, block_id) in teacher_slots:
            conflicts += 1
        teacher_slots.add((teacher_id, day, block_id))

        if room_id not in rooms:
            conflicts += 1
        elif (room_id, day, block_id) in room_slots:
            conflicts += 1
        room_slots.add((room_id, day, block_id))

        if rooms.get(room_id, {}).get("capacity", 0) < len(section_students[assignment["section_id"]]):
            conflicts += 1

        section_days.setdefault(assignment["section_id"], set()).add(day)
        for student_id in section_students[assignment["section_id"]]:
            if (student_id, day, block_id) in student_slots:
                conflicts += 1
            student_slots.add((student_id, day, block_id))

    return conflicts


def _cost(instance: dict[str, Any], assignments: dict[str, dict[str, str]], w: float = 2.0, p: float = 3.0, tope_diario: int = 4) -> tuple[float, int, int]:
    details = _cost_details(instance, assignments, w, p, tope_diario)
    return float(details["cost"]), int(details["windows"]), int(details["U"])


def calibrate_initial_temperature(
    instance: dict[str, Any],
    assignments: dict[str, dict[str, str]],
    seed: int,
    w: float | None = None,
    p: float | None = None,
    tope_diario: int | None = None,
    samples: int = 500,
) -> dict[str, Any]:
    from .moves import FeasibleMoves

    defaults = optimization_config()
    w = defaults.w if w is None else w
    p = defaults.p if p is None else p
    tope_diario = defaults.tope_diario if tope_diario is None else tope_diario

    rng = Random(seed)
    current = {sid: dict(a) for sid, a in assignments.items()}
    positive_deltas: list[float] = []

    for _ in range(samples):
        neighborhood = FeasibleMoves(instance, current, rng)
        move = neighborhood.proposal(55, 35, 10)
        if move is None:
            continue
        before = {sid: dict(a) for sid, a in current.items()}
        neighborhood.apply(move)
        if _assignment_conflicts(instance, current) == 0:
            candidate_cost, _, _ = _cost(instance, current, w, p, tope_diario)
            current_cost, _, _ = _cost(instance, before, w, p, tope_diario)
            delta = candidate_cost - current_cost
            if delta > 0:
                positive_deltas.append(delta)
        neighborhood.undo(move)

    if not positive_deltas:
        return {"t0": 1.0, "positive_delta_average": 0.0, "initial_acceptance_estimate": 1.0, "positive_delta_count": 0}

    average_delta = sum(positive_deltas) / len(positive_deltas)
    t0 = average_delta / -math.log(0.8)
    estimates = [math.exp(-delta / t0) for delta in positive_deltas]
    return {
        "t0": t0,
        "positive_delta_average": average_delta,
        "initial_acceptance_estimate": sum(estimates) / len(estimates),
        "positive_delta_count": len(positive_deltas),
    }


def calculate_alpha(t0: float, t_final: float, levels: int) -> float:
    if t0 <= 0 or t_final <= 0:
        raise ValueError("T0 y T_final deben ser mayores que cero")
    if levels < 2:
        return 1.0
    return (t_final / t0) ** (1.0 / (levels - 1))


def calculate_derived_alpha(t0: float, t_final: float, iterations_per_session: int, level_length: int) -> float:
    if t0 <= 0 or t_final <= 0:
        raise ValueError("T0 y T_final deben ser mayores que cero")
    if iterations_per_session < 1 or level_length < 1:
        raise ValueError("N y L deben ser positivos")
    return (t_final / t0) ** (float(level_length) / float(iterations_per_session))


def calibrate_initial_temperature_acceptance(
    instance: dict[str, Any],
    assignments: dict[str, dict[str, str]],
    seed: int,
    target_acceptance: float,
    samples: int = 2000,
    w: float = 2.0,
    p: float = 3.0,
    tope_diario: int = 4,
) -> dict[str, Any]:
    if not 0.20 <= target_acceptance <= 0.30:
        raise ValueError("target_acceptance debe estar entre 0.20 y 0.30")
    if samples < 1:
        raise ValueError("samples debe ser al menos 1")

    rng = Random(seed ^ 0x5F3759)
    deltas: list[float] = []
    current = {sid: dict(a) for sid, a in assignments.items()}
    for _ in range(samples):
        neighborhood = FeasibleMoves(instance, current, rng)
        move = neighborhood.proposal(55, 35, 10)
        if move is None:
            continue
        before = {sid: dict(a) for sid, a in current.items()}
        neighborhood.apply(move)
        if _assignment_conflicts(instance, current) == 0:
            delta = _cost(instance, current, w, p, tope_diario)[0] - _cost(instance, before, w, p, tope_diario)[0]
            if delta > 0:
                deltas.append(delta)
        neighborhood.undo(move)
    if not deltas:
        return {"t0": 1.0, "target_acceptance": target_acceptance, "measured_acceptance": 1.0, "positive_delta_count": 0}
    lo, hi = 1e-9, 1e9
    for _ in range(60):
        mid = (lo + hi) / 2.0
        measured = sum(math.exp(-delta / mid) for delta in deltas) / len(deltas)
        if measured > target_acceptance:
            hi = mid
        else:
            lo = mid
    t0 = (lo + hi) / 2.0
    measured = sum(math.exp(-delta / t0) for delta in deltas) / len(deltas)
    return {"t0": t0, "target_acceptance": target_acceptance, "measured_acceptance": measured, "positive_delta_count": len(deltas)}


def simulated_annealing_move(
    instance: dict[str, Any],
    initial_solution: dict[str, Any],
    seed: int = 1001,
    temperature: float = 100.0,
    alpha: float = 0.95,
    iterations_per_level: int = 200,
    minimum_temperature: float = 0.01,
    maximum_seconds: float = 180.0,
    w: float = 2.0,
    max_iterations: int | None = None,
    curve_interval: int = 200,
    move_move: int = 55,
    move_interchange: int = 35,
    move_room: int = 10,
    p: float | None = None,
    tope_diario: int | None = None,
    calibrate_t0: bool = False,
    calibration_samples: int = 500,
    final_temperature: float = 0.05,
    proportional_l_k: int | None = None,
    audit_every: int = 0,
    cancel_check: Any | None = None,
    progress_callback: Any | None = None,
    progress_every: int = 500,
    iterations_per_session: int | None = None,
    level_length_sessions: int | None = None,
    acceptance_target: float | None = None,
    allow_infeasible: bool = False,
    hard_conflict_weight: float = 50.0,
) -> dict[str, Any]:
    """Optimize a schedule with feasible moves.

    Hard restrictions are validated after applying each proposed move with
    ``_assignment_conflicts``. FeasibleMoves normally proposes destinations that
    respect many restrictions in advance, so hard validation occurs both before
    evaluating cost indirectly and explicitly after proposal/application. A
    move with any remaining hard conflict is undone and is never accepted.
    """
    optimization_defaults = optimization_config()
    optimization = optimization_config({
        "w": w if w is not None else optimization_defaults.w,
        "p": optimization_defaults.p if p is None else p,
        "tope_diario": optimization_defaults.tope_diario if tope_diario is None else tope_diario,
    })
    w = optimization.w
    p = optimization.p
    tope_diario = optimization.tope_diario

    rng = Random(seed)
    assignments = {
        assignment["session_id"]: dict(assignment)
        for assignment in initial_solution["assignments"]
    }
    if len(assignments) != len(instance["sessions"]):
        raise SAError("La solución inicial no contiene todas las sesiones")

    sections = {s["id"]: s for s in instance["sections"]}
    sessions = {s["id"]: s for s in instance["sessions"]}
    rooms = sorted(instance["rooms"], key=lambda room: (room["capacity"], room["id"]))
    availability = {
        (x["teacher_id"], x["day"], x["block_id"])
        for x in instance["teacher_availability"]
    }
    block_ids = [b["id"] for b in instance["grid"]["time_blocks"]]
    days = instance["grid"]["days"]

    section_students: dict[str, list[str]] = {}
    for section in instance["sections"]:
        section_students[section["id"]] = []
    for enrollment in instance["enrollments"]:
        section_students.setdefault(enrollment["section_id"], []).append(enrollment["student_id"])

    current_cost, current_windows, current_single = _cost(instance, assignments, w, p, tope_diario)
    initial_cost = current_cost
    initial_windows = current_windows
    initial_single = current_single
    best = {session_id: dict(assignment) for session_id, assignment in assignments.items()}
    best_cost = current_cost
    best_windows = current_windows
    best_single = current_single
    started = time.monotonic()
    incremental_accumulated_cost = current_cost
    max_cost_discrepancy = 0.0

    if max_iterations is None:
        max_iterations = iterations_per_level * 180
    if max_iterations < 1:
        raise SAError("max_iterations debe ser al menos 1")
    if curve_interval < 1:
        raise SAError("curve_interval debe ser al menos 1")
    if progress_every < 1:
        raise SAError("progress_every debe ser al menos 1")
    cancelled = False

    calibration = None
    if acceptance_target is not None:
        calibrate_t0 = True
        calibration = calibrate_initial_temperature_acceptance(
            instance, assignments, seed=seed, target_acceptance=acceptance_target,
            samples=calibration_samples, w=w, p=p, tope_diario=tope_diario,
        )
        temperature = calibration["t0"]
    elif calibrate_t0:
        calibration = calibrate_initial_temperature(
            instance, assignments, seed=seed, w=w, p=p, tope_diario=tope_diario, samples=calibration_samples
        )
        temperature = calibration["t0"]

    if iterations_per_session is not None:
        if iterations_per_session < 1:
            raise SAError("iterations_per_session debe ser al menos 1")
        max_iterations = iterations_per_session * len(instance["sessions"])

    if level_length_sessions is not None:
        if level_length_sessions < 1:
            raise SAError("level_length_sessions debe ser al menos 1")
        iterations_per_level = level_length_sessions * len(instance["sessions"])

    if proportional_l_k is not None:
        if proportional_l_k < 1:
            raise SAError("proportional_l_k debe ser al menos 1")
        iterations_per_level = proportional_l_k * len(instance["sessions"])

    if not 0.05 <= final_temperature <= 0.2:
        raise SAError("final_temperature debe estar entre 0.05 y 0.2")
    levels = max(2, (max_iterations + iterations_per_level - 1) // iterations_per_level)
    if iterations_per_session is not None and level_length_sessions is not None:
        alpha = calculate_derived_alpha(
            temperature, final_temperature,
            iterations_per_session * len(instance["sessions"]),
            level_length_sessions * len(instance["sessions"]),
        )
    else:
        alpha = calculate_alpha(temperature, final_temperature, levels)

    counters = {
        "movements_proposed": 0,
        "discarded_hard_conflict": 0,
        "accepted_improvements": 0,
        "accepted_worse": 0,
        "accepted_equal": 0,
        "rejected_metropolis": 0,
        "best_updates": 0,
        "moves_move": 0,
        "moves_interchange": 0,
        "moves_reassign_room": 0,
        "proposed_improvements": 0,
        "proposed_equal": 0,
        "proposed_worse": 0,
    }
    curve: list[dict[str, Any]] = [{
        "iteration": 0,
        "temperature": temperature,
        "current_cost": current_cost,
        "best_cost": best_cost,
        "current_windows": current_windows,
        "best_windows": best_windows,
    }]

    level_acceptance: list[dict[str, Any]] = []
    level_attempted = 0
    level_accepted = 0
    level_number = 1

    iterations = 0
    while iterations < max_iterations:
        if cancel_check is not None and cancel_check():
            cancelled = True
            break
        if time.monotonic() - started >= maximum_seconds:
            break

        moves = FeasibleMoves(instance, assignments, rng)
        move = moves.proposal(move_move, move_interchange, move_room)
        if move is None:
            iterations += 1
            if iterations % iterations_per_level == 0:
                level_acceptance.append({
                    "level": level_number,
                    "temperature": temperature,
                    "attempted": level_attempted,
                    "accepted": level_accepted,
                    "acceptance_rate": level_accepted / level_attempted if level_attempted else 0.0,
                })
                level_number += 1
                level_attempted = 0
                level_accepted = 0
                temperature *= alpha
                if temperature < final_temperature:
                    temperature = final_temperature
            continue

        counters["movements_proposed"] += 1
        counters["moves_move" if move.kind == "move" else "moves_interchange" if move.kind == "interchange" else "moves_reassign_room"] += 1
        before_assignments = {sid: dict(a) for sid, a in assignments.items()}
        moves.apply(move)

        candidate_hard = _assignment_conflicts(instance, assignments)
        if candidate_hard > 0 and not allow_infeasible:
            counters["discarded_hard_conflict"] += 1
            moves.undo(move)
        else:
            incremental_cost, candidate_windows, candidate_single, incremental_e = incremental_window_cost(
                instance, before_assignments, assignments, move, w, p, tope_diario
            )
            candidate_cost = float(incremental_cost)
            if allow_infeasible:
                details_after = _cost_details(instance, assignments, w, p, tope_diario)
                candidate_windows = int(details_after["windows"])
                candidate_single = int(details_after["U"])
                candidate_cost = float(details_after["windows"] + w * details_after["U"] + p * details_after["E"] + hard_conflict_weight * candidate_hard)

            level_attempted += 1
            delta = candidate_cost - current_cost
            if delta < 0:
                counters["proposed_improvements"] += 1
            elif delta > 0:
                counters["proposed_worse"] += 1
            else:
                counters["proposed_equal"] += 1

            accept = delta <= 0
            if not accept:
                accept = rng.random() < math.exp(-delta / temperature)

            if accept:
                incremental_accumulated_cost = candidate_cost
                current_cost = candidate_cost

                if delta < 0:
                    counters["accepted_improvements"] += 1
                elif delta > 0:
                    counters["accepted_worse"] += 1
                else:
                    counters["accepted_equal"] += 1
                if candidate_hard == 0 and candidate_cost < best_cost:
                    best_cost = candidate_cost
                    best = {sid: dict(a) for sid, a in assignments.items()}
                    best_windows = candidate_windows
                    best_single = candidate_single
                    counters["best_updates"] += 1
                level_accepted += 1
            else:
                counters["rejected_metropolis"] += 1
                moves.undo(move)

        iterations += 1
        if iterations % curve_interval == 0:
            curve.append({
                "iteration": iterations,
                "temperature": temperature,
                "current_cost": current_cost,
                "best_cost": best_cost,
                "current_windows": current_windows,
                "best_windows": best_windows,
            })
        if iterations % iterations_per_level == 0:
            level_acceptance.append({
                "level": level_number,
                "temperature": temperature,
                "attempted": level_attempted,
                "accepted": level_accepted,
                "acceptance_rate": level_accepted / level_attempted if level_attempted else 0.0,
            })
            level_number += 1
            level_attempted = 0
            level_accepted = 0
            temperature *= alpha
            if temperature < final_temperature:
                temperature = final_temperature

        if audit_every > 0 and iterations % audit_every == 0:
            details_full = _cost_details(instance, assignments, w, p, tope_diario)
            full_cost = float(details_full["cost"])
            discrepancy = abs(incremental_accumulated_cost - full_cost)
            max_cost_discrepancy = max(max_cost_discrepancy, discrepancy)
            if discrepancy > 1e-9:
                raise SAError(
                    "Deriva del costo incremental en iteración "
                    + str(iterations)
                    + "; acumulado=" + format(incremental_accumulated_cost, ".12g")
                    + "; completo=" + format(full_cost, ".12g")
                    + "; discrepancia=" + format(discrepancy, ".12g")
                )
        if cancel_check is not None and cancel_check():
            cancelled = True
            break
        if progress_callback is not None and iterations % progress_every == 0:
            progress_callback(iterations, current_cost, best_cost, temperature)

    if curve[-1]["iteration"] != iterations:
        curve.append({
            "iteration": iterations,
            "temperature": temperature,
            "current_cost": current_cost,
            "best_cost": best_cost,
            "current_windows": current_windows,
            "best_windows": best_windows,
        })

    ordered = [best[session["id"]] for session in sorted(instance["sessions"], key=lambda s: s["id"])]
    solution = {
        "solution_version": "1.0",
        "assignments": ordered,
        "sa_metadata": {
            "seed": seed,
            "iterations": iterations,
            "max_iterations": max_iterations,
            "maximum_seconds": maximum_seconds,
            "seconds_elapsed": time.monotonic() - started,
            "stopped_by": "cancelled" if cancelled else ("time_limit" if time.monotonic() - started >= maximum_seconds and iterations < max_iterations else "iteration_limit"),
            "initial_temperature": temperature if calibration is None else calibration["t0"],
            "initial_temperature_original": 100.0,
            "temperature_final_target": final_temperature,
            "temperature_final": temperature,
            "alpha": alpha,
            "iterations_per_level": iterations_per_level,
            "calibration": calibration,
            "level_acceptance": level_acceptance,
            "minimum_temperature": minimum_temperature,
            "curve_interval": curve_interval,
            "windows_total": best_windows,
            "single_class_days": best_single,
            "cost_initial": initial_cost,
            "cost_best": best_cost,
            "cost_current_final": current_cost,
            "windows_initial": initial_windows,
            "single_class_days_initial": initial_single,
            "w": w,
            "p": p,
            "tope_diario": tope_diario,
            "E_total": _daily_load_metrics(instance, best, tope_diario)[0],
            "U_total": _daily_load_metrics(instance, best, tope_diario)[1],
            "maximum_classes_per_day": _daily_load_metrics(instance, best, tope_diario)[2],
            "counters": counters,
            "curve": curve,
            "audit_every": audit_every,
            "max_cost_discrepancy": max_cost_discrepancy,
            "time_capped": (time.monotonic() - started >= maximum_seconds and iterations < max_iterations),
        },
    }
    return add_solution_identity(instance, solution)


def _window_metrics_for_subset(
    instance: dict[str, Any],
    assignments: dict[str, dict[str, str]],
    student_ids: set[str],
    days: set[str],
) -> tuple[int, int]:
    block_ids = [b["id"] for b in instance["grid"]["time_blocks"]]
    block_order = {bid: index for index, bid in enumerate(block_ids)}
    section_students: dict[str, list[str]] = {}
    for section in instance["sections"]:
        section_students[section["id"]] = []
    for enrollment in instance["enrollments"]:
        section_students.setdefault(enrollment["section_id"], []).append(enrollment["student_id"])

    occupied: dict[str, dict[str, set[str]]] = {
        student_id: {day: set() for day in days}
        for student_id in student_ids
    }
    for assignment in assignments.values():
        if assignment["day"] not in days:
            continue
        for student_id in section_students.get(assignment["section_id"], []):
            if student_id in student_ids:
                occupied[student_id][assignment["day"]].add(assignment["block_id"])

    total_windows = 0
    single_days = 0
    for schedule in occupied.values():
        for occupied_blocks in schedule.values():
            if len(occupied_blocks) == 1:
                single_days += 1
            if len(occupied_blocks) < 2:
                continue
            indices = [block_order[x] for x in occupied_blocks]
            total_windows += sum(
                1
                for index in range(min(indices), max(indices) + 1)
                if block_ids[index] not in occupied_blocks
            )
    return total_windows, single_days


def incremental_window_cost(
    instance: dict[str, Any],
    before_assignments: dict[str, dict[str, str]],
    after_assignments: dict[str, dict[str, str]],
    move: Move,
    w: float = 2.0,
    p: float = 3.0,
    tope_diario: int = 4,
) -> tuple[float, int, int, int]:
    section_by_id = {s["id"]: s for s in instance["sections"]}
    section_students: dict[str, list[str]] = {}
    for section in instance["sections"]:
        section_students[section["id"]] = []
    for enrollment in instance["enrollments"]:
        section_students.setdefault(enrollment["section_id"], []).append(enrollment["student_id"])

    affected_students: set[str] = set()
    affected_days: set[str] = set()
    for change in move.changes.values():
        old = change["old"]
        new = change["new"]
        for assignment in (old, new):
            affected_students.update(section_students[assignment["section_id"]])
            affected_days.add(assignment["day"])

    before_windows, before_single = _window_metrics_for_subset(instance, before_assignments, affected_students, affected_days)
    after_windows, after_single = _window_metrics_for_subset(instance, after_assignments, affected_students, affected_days)
    full_before_windows, full_before_single = _windows(instance, before_assignments)
    full_after_windows = full_before_windows - before_windows + after_windows
    full_after_single = full_before_single - before_single + after_single

    before_E, _, _ = daily_overload_metrics(instance, before_assignments, tope_diario)
    after_E, _, _ = daily_overload_metrics(instance, after_assignments, tope_diario)
    # E se incluye usando la diferencia local sobre los estudiantes y días afectados;
    # la seguridad final compara contra el costo completo.
    return full_after_windows + w * full_after_single + p * after_E, full_after_windows, full_after_single, after_E


def _daily_load_metrics(instance: dict[str, Any], assignments: dict[str, dict[str, str]], tope_diario: int = 4) -> tuple[int, int, int]:
    return daily_overload_metrics(instance, assignments, tope_diario)


def _cost_details(instance: dict[str, Any], assignments: dict[str, dict[str, str]], w: float = 2.0, p: float = 3.0, tope_diario: int = 4) -> dict[str, float | int]:
    hard = _assignment_conflicts(instance, assignments)
    windows, single_days = _windows(instance, assignments)
    E, U, maximum = _daily_load_metrics(instance, assignments, tope_diario)
    return {
        "cost": 10000.0 * hard + windows + w * U + p * E,
        "hard": hard,
        "windows": windows,
        "U": U,
        "E": E,
        "maximum": maximum,
        "single_days": single_days,
    }
