import os
import uuid

from fastapi import FastAPI, File, UploadFile

from pipelines.gene import run_gene
from services.common import persist_result, persist_upload
from shared.schemas import GeneAnalysisOutput

app = FastAPI(title="Gene Service", version="0.1.0")


@app.post("/gene", response_model=GeneAnalysisOutput)
async def gene_endpoint(file: UploadFile = File(...), job_id: str | None = None, sample_id: str = "sample-001"):
    job_id = job_id or str(uuid.uuid4())
    payload = await file.read()
    upload_path = persist_upload(job_id, file.filename, payload)
    reference = os.environ.get("REFERENCE_GENOME", "GRCh38")
    mode = os.environ.get("GENE_MODE", "default")
    response = run_gene(job_id, sample_id=sample_id, vcf_path=upload_path, reference_genome=reference, mode=mode)
    persist_result(job_id, "gene.json", response.model_dump())
    return response


@app.get("/health")
def health():
    return {
        "status": "ok",
        "model_stack": os.environ.get("GENE_MODEL_STACK", "EVEscape,CADD,BioMedLM"),
        "mode": os.environ.get("GENE_MODE", "default"),
    }
