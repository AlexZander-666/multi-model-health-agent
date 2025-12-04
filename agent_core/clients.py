import os
from pathlib import Path
from typing import Optional

import httpx
from fastapi.concurrency import run_in_threadpool

from pipelines.dialogue import run_dialogue
from pipelines.gene import run_gene
from pipelines.intervention import run_intervention
from pipelines.medical import run_medical
from pipelines.ocr import run_ocr
from shared.schemas import (
    DialogueResponse,
    GeneAnalysisOutput,
    MedicalAnalysisOutput,
    OCRResponse,
    InterventionOutput,
)
from shared.utils import env_bool

INLINE_SERVICES = env_bool("INLINE_SERVICES", False)

SERVICE_URLS = {
    "ocr": os.environ.get("OCR_SERVICE_URL", "http://svc_ocr:8081"),
    "gene": os.environ.get("GENE_SERVICE_URL", "http://svc_gene:8082"),
    "medical": os.environ.get("MEDICAL_SERVICE_URL", "http://svc_medical:8083"),
    "intervention": os.environ.get("INTERVENTION_SERVICE_URL", "http://svc_intervention:8084"),
    "dialogue": os.environ.get("DIALOGUE_SERVICE_URL", "http://svc_dialogue:8085"),
}


async def call_ocr(job_id: str, path: Path, client: httpx.AsyncClient) -> OCRResponse:
    if INLINE_SERVICES:
        engine = "paddleocr" if os.environ.get("DOTS_AVAILABLE", "true").lower() == "false" else os.environ.get("OCR_ENGINE", "dots.ocr")
        model_version = os.environ.get("OCR_MODEL_VERSION", "dots.ocr@0.7")
        return await run_in_threadpool(run_ocr, job_id, path, engine, model_version)

    files = {"file": (path.name, path.read_bytes(), "application/octet-stream")}
    resp = await client.post(f"{SERVICE_URLS['ocr']}/ocr", params={"job_id": job_id}, files=files)
    resp.raise_for_status()
    return OCRResponse.model_validate(resp.json())


async def call_gene(job_id: str, sample_id: str, path: Path, client: httpx.AsyncClient) -> GeneAnalysisOutput:
    if INLINE_SERVICES:
        reference = os.environ.get("REFERENCE_GENOME", "GRCh38")
        mode = os.environ.get("GENE_MODE", "default")
        return await run_in_threadpool(run_gene, job_id, sample_id, path, reference, mode)

    files = {"file": (path.name, path.read_bytes(), "text/plain")}
    params = {"job_id": job_id, "sample_id": sample_id}
    resp = await client.post(f"{SERVICE_URLS['gene']}/gene", params=params, files=files)
    resp.raise_for_status()
    return GeneAnalysisOutput.model_validate(resp.json())


async def call_medical(job_id: str, markdown: str, source_docs: list[str], client: httpx.AsyncClient) -> MedicalAnalysisOutput:
    if INLINE_SERVICES:
        return await run_in_threadpool(run_medical, job_id, markdown, "anon-001", source_docs, "default")

    payload = {"markdown": markdown, "source_docs": source_docs, "job_id": job_id}
    resp = await client.post(f"{SERVICE_URLS['medical']}/medical", json=payload)
    resp.raise_for_status()
    return MedicalAnalysisOutput.model_validate(resp.json())


async def call_intervention(
    job_id: str,
    gene_summary: GeneAnalysisOutput,
    medical_summary: MedicalAnalysisOutput,
    client: httpx.AsyncClient,
) -> InterventionOutput:
    if INLINE_SERVICES:
        return await run_in_threadpool(run_intervention, job_id, gene_summary, medical_summary, "default")

    payload = {"gene_summary": gene_summary.model_dump(), "medical_summary": medical_summary.model_dump(), "job_id": job_id}
    resp = await client.post(f"{SERVICE_URLS['intervention']}/intervention", json=payload)
    resp.raise_for_status()
    return InterventionOutput.model_validate(resp.json())


async def call_dialogue(
    job_id: str,
    user_query: str,
    gene_summary: GeneAnalysisOutput,
    medical_summary: MedicalAnalysisOutput,
    intervention_output: InterventionOutput,
    client: httpx.AsyncClient,
    mode: str = "local",
    model_id: Optional[str] = None,
) -> DialogueResponse:
    if INLINE_SERVICES:
        return await run_in_threadpool(
            run_dialogue,
            job_id,
            user_query,
            gene_summary,
            medical_summary,
            intervention_output,
            model_id or os.environ.get("DIALOGUE_MODEL_ID", "Qwen3-Max"),
            mode,
        )

    payload = {
        "user_query": user_query,
        "gene_summary": gene_summary.model_dump(),
        "medical_summary": medical_summary.model_dump(),
        "intervention_output": intervention_output.model_dump(),
        "job_id": job_id,
        "mode": mode,
    }
    resp = await client.post(f"{SERVICE_URLS['dialogue']}/chat", json=payload)
    resp.raise_for_status()
    return DialogueResponse.model_validate(resp.json())
