from pathlib import Path
from typing import Tuple

from shared.logs import log_service_event
from shared.pii import sanitize_text
from shared.schemas import OCRResponse
from shared.utils import now_iso


def _read_file_text(path: Path) -> Tuple[str, bool]:
    suffix = path.suffix.lower()
    if suffix in {".txt", ".md", ".markdown"}:
        data = path.read_text(encoding="utf-8", errors="ignore")
        return data, True
    try:
        data = path.read_text(encoding="utf-8")
        return data, True
    except UnicodeDecodeError:
        payload = path.read_bytes()[:128]
        return f"[binary:{suffix}] {payload.hex()}", False


def run_ocr(job_id: str, file_path: Path, engine: str, model_version: str) -> OCRResponse:
    raw_text, textual = _read_file_text(file_path)
    sanitized = sanitize_text(raw_text)
    markdown = sanitized["text"] if sanitized["redacted"] else raw_text
    confidence = 0.92 if textual else 0.65
    response = OCRResponse(
        job_id=job_id,
        engine=engine,
        model_version=model_version,
        avg_confidence=round(confidence, 3),
        markdown=markdown,
        source_path=str(file_path),
        evidence_refs=[],
    )
    log_service_event(
        "ocr",
        {
            "job_id": job_id,
            "engine": engine,
            "model_version": model_version,
            "avg_confidence": response.avg_confidence,
            "status": "succeeded",
            "generated_at": now_iso(),
        },
    )
    return response
