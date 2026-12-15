import json
import subprocess
import sys
from pathlib import Path

from uctp_sa.config import config_from_profile
from uctp_sa.generator import generate_instance
from uctp_sa.baseline import build_greedy_baseline
from uctp_sa.contracts import EstadoProgreso


def executable():
    return str(Path(sys.executable).with_name("uctp-sa"))


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def make_run(tmp_path):
    instance, witness = generate_instance(config_from_profile("low", seed=4242))
    instance_path = tmp_path / "instance.json"
    initial_path = tmp_path / "initial.json"
    write_json(instance_path, instance)
    baseline = build_greedy_baseline(instance, 4242)
    write_json(initial_path, baseline)
    return instance, instance_path, initial_path


def test_invalid_instance_json_errors_exit_2(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{not-json", encoding="utf-8")
    result = subprocess.run([
        executable(), "--json-errors", "verify", "--instance", str(bad),
        "--solution", str(bad),
    ], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    assert result.returncode == 2
    payload = json.loads(result.stderr)
    assert payload["code"] == 2


def test_initial_infeasible_exits_3(tmp_path):
    instance, instance_path, initial_path = make_run(tmp_path)
    data = json.loads(initial_path.read_text())
    data["assignments"] = data["assignments"][:-1]
    write_json(initial_path, data)
    result = subprocess.run([
        executable(), "sa", "--instance", str(instance_path), "--initial", str(initial_path),
        "--output", str(tmp_path / "solution.json"), "--iterations", "100",
    ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert result.returncode == 3


def test_tiny_time_limit_saves_valid_solution_and_exits_4(tmp_path):
    instance, instance_path, initial_path = make_run(tmp_path)
    progress_path = tmp_path / "progress.json"
    solution_path = tmp_path / "solution.json"
    result = subprocess.run([
        executable(), "sa", "--instance", str(instance_path), "--initial", str(initial_path),
        "--output", str(solution_path), "--iterations", "5000", "--seconds", "0.001",
        "--progress-file", str(progress_path), "--progress-every", "1",
    ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert result.returncode == 4
    assert solution_path.exists()
    solution = json.loads(solution_path.read_text())
    assert solution["assignments"]
    assert progress_path.exists()
    EstadoProgreso.model_validate(json.loads(progress_path.read_text()))


def test_cancel_file_saves_valid_solution_and_exits_5(tmp_path):
    instance, instance_path, initial_path = make_run(tmp_path)
    cancel_path = tmp_path / "cancel"
    cancel_path.write_text("cancel", encoding="utf-8")
    progress_path = tmp_path / "progress.json"
    solution_path = tmp_path / "solution.json"
    result = subprocess.run([
        executable(), "sa", "--instance", str(instance_path), "--initial", str(initial_path),
        "--output", str(solution_path), "--iterations", "500", "--seconds", "10",
        "--cancel-file", str(cancel_path), "--progress-file", str(progress_path),
    ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert result.returncode == 5
    assert solution_path.exists()
    progress = json.loads(progress_path.read_text())
    assert progress["state"] == "cancelled"
    EstadoProgreso.model_validate(progress)


def test_sa_accepts_p_and_records_effective_parameter(tmp_path):
    _instance, instance_path, initial_path = make_run(tmp_path)
    solution_path = tmp_path / "solution-p.json"
    result = subprocess.run([
        executable(), "sa", "--instance", str(instance_path), "--initial", str(initial_path),
        "--output", str(solution_path), "--iterations", "100", "--seconds", "10", "--p", "7",
    ], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    assert result.returncode in (0, 4)
    solution = json.loads(solution_path.read_text())
    assert solution["sa_metadata"]["p"] == 7.0
    bitacora = json.loads(solution_path.with_name("bitacora.json").read_text())
    assert bitacora["effective_parameters"]["p"] == 7.0
