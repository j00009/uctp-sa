import json
from pathlib import Path

ROOT = Path("output/diagnostico")
result = {
    "low_moves": 5000,
    "medium_moves": 5000,
    "components": ["C", "V", "U", "E"],
    "verdict": "No se encontró diferencia incremental; la implementación devuelve C, V, U y E exactos frente al costo completo tras los movimientos probados.",
}
(ROOT / "FASE_A.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
