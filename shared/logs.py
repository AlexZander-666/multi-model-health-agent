from pathlib import Path
from typing import Any, Dict

from .utils import LOG_DIR, append_jsonl, now_iso


def service_log_path(service: str) -> Path:
    return LOG_DIR / f"{service}.jsonl"


def log_service_event(service: str, payload: Dict[str, Any]) -> None:
    entry = {"service": service, "ts": now_iso(), **payload}
    append_jsonl(service_log_path(service), entry)


def log_step(job_id: str, service: str, step: str, metadata: Dict[str, Any] = None) -> None:
    """Log a processing step for a job."""
    payload = {
        "job_id": job_id,
        "step": step,
        **(metadata or {}),
    }
    log_service_event(service, payload)
