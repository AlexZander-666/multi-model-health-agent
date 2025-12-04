import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_RAW_DIR = DATA_DIR / "raw"
DATA_RESULTS_DIR = DATA_DIR / "results"
LOG_DIR = BASE_DIR / "logs"
MODELS_DIR = BASE_DIR / "models"

for path in (DATA_RAW_DIR, DATA_RESULTS_DIR, LOG_DIR, MODELS_DIR):
    path.mkdir(parents=True, exist_ok=True)


def append_jsonl(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")


def env_bool(name: str, default: bool = False) -> bool:
    if name not in os.environ:
        return default
    return os.environ[name].lower() in {"1", "true", "yes", "on"}


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
