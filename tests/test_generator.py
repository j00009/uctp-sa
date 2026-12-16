from uctp_sa.config import GeneratorConfig, config_from_profile
from uctp_sa.generator import generate_instance
from uctp_sa.validation import validate_instance, validate_solution

def test_low_profile_is_valid_and_feasible():
    cfg = config_from_profile("low", seed=1001)
    instance, solution = generate_instance(cfg)
    assert len(instance["sections"]) == 30
    assert len(instance["students"]) == 300
    assert len(instance["sessions"]) == 60
    assert validate_instance(instance) == []
    assert validate_solution(instance, solution) == []

def test_same_seed_is_reproducible():
    cfg1 = config_from_profile("low", seed=77)
    cfg2 = config_from_profile("low", seed=77)
    assert generate_instance(cfg1) == generate_instance(cfg2)

def test_custom_grid():
    cfg = GeneratorConfig(
        sections=6, students=10, teachers=3, rooms=4,
        sessions_per_section=2, seed=42,
        days=["LUNES", "MARTES", "MIERCOLES"],
        time_blocks=[
            {"id": "A", "start": "08:00", "end": "09:30"},
            {"id": "B", "start": "09:45", "end": "11:15"},
            {"id": "C", "start": "11:30", "end": "13:00"},
        ],
    ).normalized()
    instance, solution = generate_instance(cfg)
    assert validate_solution(instance, solution) == []


def test_cli_generate_respects_medium_profile(tmp_path, monkeypatch):
    import sys
    from uctp_sa.cli import main
    import json

    out_dir = tmp_path / "med"
    monkeypatch.setattr(
        sys,
        "argv",
        ["uctp-sa", "generate", "--profile", "medium", "--seed", "2103", "--output", str(out_dir)],
    )
    main()
    inst = json.loads((out_dir / "instance.json").read_text(encoding="utf-8"))
    assert len(inst["sections"]) == 75
    assert len(inst["students"]) == 750
    assert len(inst["teachers"]) == 35
    assert len(inst["rooms"]) == 20
