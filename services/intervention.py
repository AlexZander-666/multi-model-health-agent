import os
import uuid
from typing import Optional

from fastapi import FastAPI
from pydantic import BaseModel

from pipelines.intervention import run_intervention
from services.common import persist_result
from shared.schemas import GeneAnalysisOutput, InterventionOutput, MedicalAnalysisOutput

app = FastAPI(title="Intervention Service", version="0.1.0")


class InterventionRequest(BaseModel):
    gene_summary: GeneAnalysisOutput
    medical_summary: MedicalAnalysisOutput
    job_id: Optional[str] = None
    mode: str = "default"


@app.post("/intervention", response_model=InterventionOutput)
def intervention_endpoint(payload: InterventionRequest):
    job_id = payload.job_id or str(uuid.uuid4())
    response = run_intervention(
        job_id=job_id,
        gene_summary=payload.gene_summary,
        medical_summary=payload.medical_summary,
        mode=payload.mode,
    )
    persist_result(job_id, "intervention.json", response.model_dump())
    return response


@app.get("/health")
def health():
    return {
        "status": "ok",
        "model_stack": os.environ.get("INTERVENTION_MODEL_STACK", "MedAlpaca 7B,BioMedLM"),
    }
