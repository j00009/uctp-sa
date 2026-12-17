import json
import math
import statistics
import time
from pathlib import Path
from random import Random

from uctp_sa.baseline import build_greedy_baseline
from uctp_sa.config import config_from_profile
from uctp_sa.generator import generate_instance
from uctp_sa.moves import FeasibleMoves
from uctp_sa.sa import simulated_annealing_move, _cost, _assignment_conflicts

ROOT = Path("output/diagnostico")
ROOT.mkdir(parents=True, exist_ok=True)


def destination_counts(instance, assignments):
    sections = {s["id"]: s for s in instance["sections"]}
    section_students = {}
    for section in instance["sections"]:
        section_students[section["id"]] = []
    for enrollment in instance["enrollments"]:
        section_students.setdefault(enrollment["section_id"], []).append(enrollment["student_id"])
    availability = {(x["teacher_id"], x["day"], x["block_id"]) for x in instance["teacher_availability"]}
    rooms = sorted(instance["rooms"], key=lambda r: (r["capacity"], r["id"]))
    days = instance["grid"]["days"]
    blocks = [b["id"] for b in instance["grid"]["time_blocks"]]

    counts = []
    for session_id, old in assignments.items():
        section_id = old["section_id"]
        section = sections[section_id]
        teacher_id = section["teacher_id"]
        students = section_students[section_id]
        sibling_days = {a["day"] for sid, a in assignments.items() if sid != session_id and a["section_id"] == section_id}
        teacher_busy = {(teacher_id, a["day"], a["block_id"]) for sid, a in assignments.items() if sid != session_id and sections[a["section_id"]]["teacher_id"] == teacher_id}
        room_busy = {(a["room_id"], a["day"], a["block_id"]) for sid, a in assignments.items() if sid != session_id}
        student_busy = {(student_id, a["day"], a["block_id"]) for sid, a in assignments.items() if sid != session_id for student_id in section_students[a["section_id"]]}
        n = 0
        for day in days:
            if day in sibling_days:
                continue
            for block_id in blocks:
                if (teacher_id, day, block_id) not in availability:
                    continue
                if (teacher_id, day, block_id) in teacher_busy:
                    continue
                if any((student_id, day, block_id) in student_busy for student_id in students):
                    continue
                for room in rooms:
                    room_id = room["id"]
                    if room["capacity"] < max(len(students), section["capacity"]):
                        continue
                    if (room_id, day, block_id) not in room_busy:
                        n += 1
                        break
        counts.append(n)
    counts.sort()
    return {
        "minimum": counts[0] if counts else 0,
        "median": statistics.median(counts) if counts else 0,
        "maximum": counts[-1] if counts else 0,
        "zero_or_one_percent": 100.0 * sum(n <= 1 for n in counts) / len(counts) if counts else 0.0,
        "zero_percent": 100.0 * sum(n == 0 for n in counts) / len(counts) if counts else 0.0,
    }


def sample_interchanges(instance, assignments, rng, samples=5000):
    neighborhood = FeasibleMoves(instance, assignments, rng)
    session_ids = sorted(assignments)
    feasible = 0
    for _ in range(samples):
        if len(session_ids) < 2:
            break
        first = rng.choice(session_ids)
        second = rng.choice([sid for sid in session_ids if sid != first])
        move = neighborhood.interchange()
        if move is not None:
            feasible += 1
    return 100.0 * feasible / samples if samples else 0.0


def calibration_25(instance, assignments, seed, samples=2000):
    rng = Random(seed ^ 0x5F3759)
    deltas = []
    current = {sid: dict(a) for sid, a in assignments.items()}
    for _ in range(samples):
        neighborhood = FeasibleMoves(instance, current, rng)
        move = neighborhood.proposal(55, 35, 10)
        if move is None:
            continue
        before = {sid: dict(a) for sid, a in current.items()}
        neighborhood.apply(move)
        if _assignment_conflicts(instance, current) == 0:
            delta = _cost(instance, current, 2.0, 3.0, 4)[0] - _cost(instance, before, 2.0, 3.0, 4)[0]
            if delta > 0:
                deltas.append(delta)
        neighborhood.undo(move)
    if not deltas:
        return {"t0": 1.0, "measured_acceptance": 1.0, "positive_delta_count": 0}
    lo, hi = 1e-9, 1e9
    for _ in range(60):
        mid = (lo + hi) / 2
        measured = sum(math.exp(-delta / mid) for delta in deltas) / len(deltas)
        if measured > 0.25:
            hi = mid
        else:
            lo = mid
    t0 = (lo + hi) / 2
    measured = sum(math.exp(-delta / t0) for delta in deltas) / len(deltas)
    return {"t0": t0, "measured_acceptance": measured, "positive_delta_count": len(deltas)}


result = {}
for profile in ("low", "high"):
    instance = generate_instance(config_from_profile(profile, seed=2027))[0]
    baseline = build_greedy_baseline(instance, seed=2027)
    assignments = {a["session_id"]: dict(a) for a in baseline["assignments"]}
    rng = Random(2027)
    result[profile] = {
        "sessions": len(instance["sessions"]),
        "destination_counts": destination_counts(instance, assignments),
        "interchange_pairs_sampled": 5000,
        "interchange_feasible_percent": sample_interchanges(instance, assignments, rng, 5000),
        "calibration_25": calibration_25(instance, assignments, 2027, 2000),
    }

    started = time.monotonic()
    solution = simulated_annealing_move(instance, baseline, seed=2027, temperature=100.0, max_iterations=2000, maximum_seconds=600.0, audit_every=500)
    elapsed = time.monotonic() - started
    meta = solution["sa_metadata"]
    counter = meta["counters"]
    signed = {
        "accepted_improvements": counter["accepted_improvements"],
        "accepted_worse": counter["accepted_worse"],
        "accepted_equal": counter["accepted_equal"],
        "rejected_metropolis": counter["rejected_metropolis"],
        "proposed_improvements": counter.get("proposed_improvements", 0),
        "proposed_worse": counter.get("proposed_worse", 0),
        "proposed_equal": counter.get("proposed_equal", 0),
    }
    result[profile].update({
        "run_2000_seconds": elapsed,
        "iterations_per_second": meta["iterations"] / elapsed if elapsed else 0.0,
        "signed_categories": signed,
        "level_acceptance": meta["level_acceptance"],
        "hard_conflicts_discrepancy": meta["max_cost_discrepancy"],
        "windows_final": meta["windows_total"],
        "baseline_windows": _cost(instance, assignments, 2.0, 3.0, 4)[1],
    })

(ROOT / "fase_b.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(result, ensure_ascii=False, indent=2))
