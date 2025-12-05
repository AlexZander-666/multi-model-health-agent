import os
import uuid
from typing import Optional

from fastapi import FastAPI
from pydantic import BaseModel

from pipelines.dialogue import run_dialogue
from services.common import persist_result
from shared.schemas import DialogueResponse, GeneAnalysisOutput, InterventionOutput, MedicalAnalysisOutput

app = FastAPI(title="Dialogue Service", version="0.1.0")


class DialogueRequest(BaseModel):
    user_query: str
    gene_summary: GeneAnalysisOutput
    medical_summary: MedicalAnalysisOutput
    intervention_output: InterventionOutput
    job_id: Optional[str] = None
    mode: str = "local"


@app.post("/chat", response_model=DialogueResponse)
def chat_endpoint(payload: DialogueRequest):
    job_id = payload.job_id or str(uuid.uuid4())
    model_id = os.environ.get("DIALOGUE_MODEL_ID", "Qwen3-Max")
    response = run_dialogue(
        job_id=job_id,
        user_query=payload.user_query,
        gene_summary=payload.gene_summary,
        medical_summary=payload.medical_summary,
        intervention_output=payload.intervention_output,
        model_id=model_id,
        mode=payload.mode,
    )
    persist_result(job_id, "dialogue.json", response.model_dump())
    return response


@app.get("/health")
def health():
    return {
        "status": "ok",
        "model_id": os.environ.get("DIALOGUE_MODEL_ID", "Qwen3-Max"),
        "mode": os.environ.get("DIALOGUE_MODE", "local"),
    }
