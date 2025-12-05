import os
import uuid
from typing import List, Optional

from fastapi import FastAPI
from pydantic import BaseModel, Field

from pipelines.medical import run_medical
from services.common import persist_result
from shared.schemas import MedicalAnalysisOutput

app = FastAPI(title="Medical Service", version="0.1.0")


class MedicalRequest(BaseModel):
    markdown: str
    patient_id: str = "anon-001"
    source_docs: List[str] = Field(default_factory=list)
    job_id: Optional[str] = None
    mode: str = "default"


@app.post("/medical", response_model=MedicalAnalysisOutput)
def medical_endpoint(payload: MedicalRequest):
    job_id = payload.job_id or str(uuid.uuid4())
    response = run_medical(
        job_id=job_id,
        markdown_text=payload.markdown,
        patient_id=payload.patient_id,
        source_docs=payload.source_docs,
        mode=payload.mode,
    )
    persist_result(job_id, "medical.json", response.model_dump())
    return response


@app.get("/health")
def health():
    return {
        "status": "ok",
        "model_stack": os.environ.get("MEDICAL_MODEL_STACK", "ClinicalBERT,BioMedLM"),
    }
