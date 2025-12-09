import os
import uuid

from fastapi import FastAPI, File, UploadFile

from pipelines.gene import run_gene
from pipelines.gene_genos import run_gene_genos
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
    
    # 根据模式选择不同的处理流程
    if mode == "genos":
        genos_mode = os.environ.get("GENOS_MODE", "api")  # "api" or "local"
        response = run_gene_genos(job_id, sample_id=sample_id, vcf_path=upload_path, 
                                  reference_genome=reference, mode=genos_mode)
    else:
        response = run_gene(job_id, sample_id=sample_id, vcf_path=upload_path, 
                           reference_genome=reference, mode=mode)
    
    persist_result(job_id, "gene.json", response.model_dump())
    return response


@app.get("/health")
def health():
    mode = os.environ.get("GENE_MODE", "default")
    if mode == "genos":
        model_stack = f"Genos-1.2B ({os.environ.get('GENOS_MODE', 'api')})"
    else:
        model_stack = os.environ.get("GENE_MODEL_STACK", "EVEscape,CADD,BioMedLM")
    
    return {
        "status": "ok",
        "model_stack": model_stack,
        "mode": mode,
    }
