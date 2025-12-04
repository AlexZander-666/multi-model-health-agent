import json
from pathlib import Path
from typing import Any, Dict

from shared.utils import DATA_RESULTS_DIR, LOG_DIR, append_jsonl, now_iso

RUN_SUMMARY_LOG = LOG_DIR / "run_summary.jsonl"


def _job_dir(job_id: str) -> Path:
    path = DATA_RESULTS_DIR / job_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_job_state(job_id: str, payload: Dict[str, Any]) -> Path:
    path = _job_dir(job_id) / "pipeline_state.json"
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
    return path


def read_job_state(job_id: str) -> Dict[str, Any]:
    path = _job_dir(job_id) / "pipeline_state.json"
    if not path.exists():
        raise FileNotFoundError(f"job {job_id} not found")
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def append_run_summary(entry: Dict[str, Any]) -> None:
    payload = {"created_at": now_iso(), **entry}
    append_jsonl(RUN_SUMMARY_LOG, payload)
