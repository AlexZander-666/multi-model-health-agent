import json
from pathlib import Path

from shared.utils import DATA_RAW_DIR, DATA_RESULTS_DIR


def persist_upload(job_id: str, upload_name: str, data: bytes) -> Path:
    job_dir = DATA_RAW_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    target = job_dir / upload_name
    target.write_bytes(data)
    return target


def persist_result(job_id: str, filename: str, payload: dict) -> Path:
    result_dir = DATA_RESULTS_DIR / job_id
    result_dir.mkdir(parents=True, exist_ok=True)
    target = result_dir / filename
    with target.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
    return target
