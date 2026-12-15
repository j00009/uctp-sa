from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, TypeVar

from pydantic import BaseModel

from .migration import migrate_document


T = TypeVar("T", bound=BaseModel)


def utc_now() -> str:
    return "1970-01-01T00:00:00Z"


def canonical_instance(instance: dict[str, Any]) -> dict[str, Any]:
    """Return instance data suitable for canonical hashing (keys sorted on serialization)."""
    return instance


def canonical_json_hash(instance: dict[str, Any]) -> str:
    import hashlib

    payload = json.dumps(instance, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def validate_document(model: type[T], data: dict[str, Any], kind: str) -> T:
    return model.model_validate(migrate_document(kind, data))


def read_document(path: str | Path, model: type[T], kind: str) -> T:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("El documento raíz debe ser un objeto JSON")
    return validate_document(model, data, kind)


def add_solution_identity(instance: dict[str, Any], solution: dict[str, Any]) -> dict[str, Any]:
    """Attach v1 identity fields without changing assignments or SA metadata."""
    result = dict(solution)
    result["schema_version"] = "1.0"
    result["solution_version"] = "1.0"
    result.setdefault("generated_by", "uctp-sa")
    result.setdefault("created_at", utc_now())
    result["instance_id"] = str(instance.get("metadata", {}).get("instance_id", "unknown"))
    result["instance_sha256"] = canonical_json_hash(instance)
    return result


def validate_solution_identity(instance: dict[str, Any], solution: dict[str, Any]) -> str | None:
    instance_id = str(instance.get("metadata", {}).get("instance_id", "unknown"))
    expected_hash = canonical_json_hash(instance)
    if solution.get("instance_id") not in (None, instance_id):
        return "instance_id"
    if solution.get("instance_sha256") not in (None, expected_hash):
        return "instance_sha256"
    return None


def atomic_write_json(path: str | Path, data: dict[str, Any] | list[Any]) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{destination.name}.", suffix=".tmp", dir=str(destination.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2, allow_nan=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, destination)
    except Exception:
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass
        raise
