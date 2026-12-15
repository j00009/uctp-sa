import json
import subprocess
import sys
from pathlib import Path

from uctp_sa.config import config_from_profile
from uctp_sa.generator import generate_instance
from uctp_sa.traceability import build_bitacora
from uctp_sa.contracts import Bitacora


def test_traceability_bitacora_validates(tmp_path):
    instance, _ = generate_instance(config_from_profile("low", seed=2027))
    bitacora = build_bitacora(instance, 2027, {"iterations": 10, "w": 2.0, "p": 3.0, "tope_diario": 4})
    Bitacora.model_validate(bitacora)
    assert len(bitacora["instance_sha256"]) == 64
    assert bitacora["git_commit"]


def test_gitignore_has_required_patterns():
    root = Path(__file__).resolve().parents[1]
    patterns = set((root / ".gitignore").read_text().splitlines())
    for pattern in ("output/", "__pycache__/", ".venv/", "*.pyc", ".pytest_cache/", "*.egg-info/"):
        assert pattern in patterns


def test_documentation_architecture_and_limits():
    root = Path(__file__).resolve().parents[1]
    readme = (root / "README.md").read_text()
    architecture = (root / "docs" / "ARQUITECTURA.md").read_text()
    assert "Códigos de salida" in readme
    assert "12 instancias" in readme
    assert "validación posterior" in architecture


def test_sa_writes_bitacora_json(tmp_path):
    instance, solution = generate_instance(config_from_profile("low", seed=2028))
    instance_path = tmp_path / "instance.json"
    initial_path = tmp_path / "initial.json"
    instance_path.write_text(json.dumps(instance), encoding="utf-8")
    initial_path.write_text(json.dumps(solution), encoding="utf-8")
    solution_path = tmp_path / "solution.json"
    executable = str(Path(sys.executable).with_name("uctp-sa"))
    result = subprocess.run([
        executable, "sa", "--instance", str(instance_path), "--initial", str(initial_path),
        "--output", str(solution_path), "--iterations", "20", "--seconds", "1",
    ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert result.returncode in (0, 4)
    bitacora = json.loads((tmp_path / "bitacora.json").read_text())
    Bitacora.model_validate(bitacora)


def test_source_modules_use_atomic_output_writes():
    root = Path(__file__).resolve().parents[1] / "src" / "uctp_sa"
    offenders = []
    for path in root.rglob("*.py"):
        if ".write_text(" in path.read_text(encoding="utf-8"):
            offenders.append(str(path))
    assert offenders == []
