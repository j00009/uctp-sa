import json
import subprocess
from pathlib import Path

import pytest
from pydantic import ValidationError

from uctp_sa.config import config_from_profile
from uctp_sa.generator import generate_instance
from uctp_sa.verifier import verify_solution
from uctp_sa.contracts import Instancia, Solucion, ReporteVerificador, ReporteEstudiantes, Bitacora, Comparacion, ResumenExperimento, EstadoProgreso
from uctp_sa.contracts.io import canonical_json_hash, migrate_document


def test_minimal_run_validates_instance_solution_and_report():
    instance, solution = generate_instance(config_from_profile("low", seed=101))
    report = verify_solution(instance, solution)
    Instancia.model_validate(instance)
    Solucion.model_validate(solution)
    ReporteVerificador.model_validate(report)


def test_contract_extra_missing_and_type_errors():
    instance, solution = generate_instance(config_from_profile("low", seed=102))
    Instancia.model_validate(instance)
    with pytest.raises(ValidationError):
        Instancia.model_validate({**instance, "extra": True})
    missing = dict(instance)
    missing.pop("grid")
    with pytest.raises(ValidationError):
        Instancia.model_validate(missing)

    bad_type = dict(instance)
    bad_type["students"] = "not-a-list"
    with pytest.raises(ValidationError):
        Instancia.model_validate(bad_type)

    with pytest.raises(ValidationError):
        Solucion.model_validate({**solution, "extra": True})
    bad_hash = dict(solution)
    bad_hash["instance_sha256"] = "g" * 64
    with pytest.raises(ValidationError):
        Solucion.model_validate(bad_hash)


def test_v01_migration_is_explicit():
    instance, solution = generate_instance(config_from_profile("low", seed=103))
    instance["schema_version"] = "0.1"
    migrated_instance = migrate_document("instance", instance)
    assert migrated_instance["schema_version"] == "1.0"

    solution["solution_version"] = "0.1"
    solution.pop("schema_version", None)
    migrated_solution = migrate_document("solution", solution)
    assert migrated_solution["solution_version"] == "1.0"
    assert migrated_solution["schema_version"] == "1.0"


def test_hash_changes_when_instance_changes():
    instance, _ = generate_instance(config_from_profile("low", seed=104))
    first = canonical_json_hash(instance)
    changed = json.loads(json.dumps(instance))
    changed["metadata"] = dict(changed["metadata"])
    changed["metadata"]["seed"] = 999
    assert canonical_json_hash(changed) != first


def test_remaining_contract_models_accept_minimal_documents():
    students = ReporteEstudiantes.model_validate({
        "schema_version": "1.0", "generated_by": "uctp-sa", "created_at": "2026-12-15T00:00:00Z",
        "estudiantes": [],
    })
    log = Bitacora.model_validate({
        "schema_version": "1.0", "generated_by": "uctp-sa", "created_at": "2026-12-15T00:00:00Z",
        "git_commit": "unknown", "git_dirty": False, "package_version": "0.1.0", "python_version": "3.12",
        "effective_parameters": {}, "seed": 1, "instance_sha256": "0" * 64,
    })
    comparison = Comparacion.model_validate({
        "schema_version": "1.0", "generated_by": "uctp-sa", "created_at": "2026-12-15T00:00:00Z",
        "comparison_version": "1.0", "baseline": {}, "optimized": {}, "comparison": {},
    })
    summary = ResumenExperimento.model_validate({
        "schema_version": "1.0", "generated_by": "uctp-sa", "created_at": "2026-12-15T00:00:00Z",
        "profile": "low", "seeds": [], "iterations": 0, "official_baseline_explanation": "", "official_baseline_values": [],
        "rows": [], "statistics": {}, "best_configuration": "a_original", "verdict_10_percent": False,
        "seeds_below_10_percent": {}, "diagnosis": None, "wilcoxon": {},
    })
    progress = EstadoProgreso.model_validate({
        "schema_version": "1.0", "generated_by": "uctp-sa", "created_at": "2026-12-15T00:00:00Z",
        "state": "queued", "iteration": 0, "total_iteraciones": 1, "costo_actual": 0.0,
        "mejor_costo": 0.0, "temperatura": 100.0, "segundos_transcurridos": 0.0,
        "updated_at": "2026-12-15T00:00:00Z",
    })
    assert students.estudiantes == []
    assert log.git_commit == "unknown"
    assert comparison.comparison_version == "1.0"
    assert summary.profile == "low"
    assert progress.state == "queued"


def test_repository_schemas_match_generated(tmp_path):
    executable = str(Path(__import__("sys").executable).with_name("uctp-sa"))
    subprocess.run([executable, "schema", "export", "--out", str(tmp_path)], check=True)
    repository = Path(__file__).resolve().parents[1] / "schemas"
    for generated in tmp_path.iterdir():
        checked_in = repository / generated.name
        assert checked_in.exists()
        assert json.loads(generated.read_text()) == json.loads(checked_in.read_text())


def test_schema_export_matches_repository(tmp_path):
    executable = str(Path(__import__("sys").executable).with_name("uctp-sa"))
    subprocess.run([executable, "schema", "export", "--out", str(tmp_path)], check=True)
    expected = {
        "instancia.schema.json", "solucion.schema.json", "reporte_verificador.schema.json",
        "reporte_estudiantes.schema.json", "bitacora.schema.json", "comparacion.schema.json",
        "resumen_experimento.schema.json", "estado_progreso.schema.json",
    }
    assert expected == {path.name for path in tmp_path.iterdir()}


def test_verify_solution_hash_mismatch_exits_two(tmp_path):
    instance, solution = generate_instance(config_from_profile("low", seed=105))
    instance_path = tmp_path / "instance.json"
    solution_path = tmp_path / "solution.json"
    from uctp_sa.contracts.io import atomic_write_json
    atomic_write_json(instance_path, instance)
    solution["instance_sha256"] = "f" * 64
    atomic_write_json(solution_path, solution)
    executable = str(Path(__import__("sys").executable).with_name("uctp-sa"))
    result = subprocess.run([
        executable, "verify", "--instance", str(instance_path), "--solution", str(solution_path)
    ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert result.returncode == 2
