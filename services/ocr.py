import os
import uuid

from fastapi import FastAPI, File, UploadFile

from pipelines.ocr import run_ocr
from services.common import persist_result, persist_upload
from shared.schemas import OCRResponse

app = FastAPI(title="OCR Service", version="0.1.0")


def _engine() -> str:
    if os.environ.get("DOTS_AVAILABLE", "true").lower() == "false":
        return "paddleocr"
    return os.environ.get("OCR_ENGINE", "dots.ocr")


@app.post("/ocr", response_model=OCRResponse)
async def ocr_endpoint(file: UploadFile = File(...), job_id: str | None = None):
    job_id = job_id or str(uuid.uuid4())
    payload = await file.read()
    upload_path = persist_upload(job_id, file.filename, payload)
    engine = _engine()
    model_version = os.environ.get("OCR_MODEL_VERSION", "dots.ocr@0.7")
    response = run_ocr(job_id, upload_path, engine=engine, model_version=model_version)
    persist_result(job_id, "ocr.json", response.model_dump())
    return response


@app.get("/health")
def health():
    return {"status": "ok", "engine": _engine(), "model_version": os.environ.get("OCR_MODEL_VERSION", "dots.ocr@0.7")}
