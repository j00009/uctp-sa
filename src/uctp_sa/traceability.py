from __future__ import annotations

import importlib.metadata
import subprocess
import sys
from pathlib import Path
from typing import Any

from .contracts.io import canonical_json_hash, utc_now


def _git_info() -> tuple[str, bool]:
    root = Path(__file__).resolve().parents[2]
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=root,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, check=True,
        ).stdout.strip()
        dirty = subprocess.run(
            ["git", "status", "--porcelain"], cwd=root,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, check=True,
        ).stdout.strip() != ""
        return commit, dirty
    except Exception:
        return "unknown", False


def build_bitacora(instance: dict[str, Any], seed: int, effective_parameters: dict[str, Any]) -> dict[str, Any]:
    commit, dirty = _git_info()
    try:
        package_version = importlib.metadata.version("uctp-sa")
    except Exception:
        package_version = "0.1.0"
    return {
        "schema_version": "1.0",
        "generated_by": "uctp-sa",
        "created_at": utc_now(),
        "git_commit": commit,
        "git_dirty": dirty,
        "package_version": package_version,
        "python_version": sys.version.split()[0],
        "effective_parameters": effective_parameters,
        "seed": seed,
        "instance_sha256": canonical_json_hash(instance),
    }
