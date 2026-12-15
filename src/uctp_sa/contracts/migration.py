from __future__ import annotations

import copy
from typing import Any

from .models import SCHEMA_VERSION


def _common(data: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(data)
    result.setdefault("schema_version", SCHEMA_VERSION)
    result.setdefault("generated_by", "uctp-sa")
    result.setdefault("created_at", "1970-01-01T00:00:00Z")
    return result


def migrate_document(kind: str, data: dict[str, Any]) -> dict[str, Any]:
    """Migrate v0.1 documents explicitly; v1.0 documents are passed through unchanged."""
    if not isinstance(data, dict):
        raise ValueError("El documento raíz debe ser un objeto JSON")

    result = copy.deepcopy(data)
    result["schema_version"] = SCHEMA_VERSION

    version = result.get("schema_version")

    if kind == "instance":
        if version in (None, "0.1"):
            result = _common(result)
        elif version != SCHEMA_VERSION:
            raise ValueError(f"Versión de instancia no soportada: {version}")

    elif kind == "solution":
        old_version = result.pop("schema_version", None)
        old_solution_version = result.get("solution_version")
        if old_version in (None, "0.1") and old_solution_version in (None, "0.1"):
            result["solution_version"] = "1.0"
            result.setdefault("instance_id", "unknown")
            result.setdefault("instance_sha256", "0" * 64)
            result = _common(result)
        elif old_solution_version == "1.0" or old_version == SCHEMA_VERSION:
            result["solution_version"] = "1.0"
            result = _common(result)
        else:
            raise ValueError(f"Versión de solución no soportada: {old_solution_version}")

    elif kind == "verifier_report":
        if result.get("report_version") in (None, "0.1"):
            result["report_version"] = "1.0"
        elif result.get("report_version") != "1.0":
            raise ValueError(f"Versión de reporte no soportada: {result.get('report_version')}")
        result = _common(result)

    elif kind == "student_report":
        result = _common(result)

    elif kind == "log":
        result = _common(result)

    elif kind == "comparison":
        if result.get("comparison_version") in (None, "0.1"):
            result["comparison_version"] = "1.0"
        elif result.get("comparison_version") != "1.0":
            raise ValueError(f"Versión de comparación no soportada: {result.get('comparison_version')}")
        result = _common(result)

    elif kind == "experiment_summary":
        result = _common(result)

    elif kind == "progress":
        result = _common(result)

    else:
        raise ValueError(f"Tipo de documento desconocido: {kind}")

    return result
