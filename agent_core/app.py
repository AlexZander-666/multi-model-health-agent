import asyncio
import os
import uuid
from pathlib import Path
from typing import Dict, List, Optional

import httpx
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from agent_core.clients import (
    call_dialogue,
    call_gene,
    call_intervention,
    call_medical,
    call_ocr,
)
from agent_core.model_catalog import models_for_role
from agent_core.storage import append_run_summary, read_job_state, save_job_state
from services.common import persist_upload
from shared.schemas import DialogueResponse, GeneAnalysisOutput, InterventionOutput, MedicalAnalysisOutput, OCRResponse
from shared.utils import now_iso

SERVICE_COMPONENTS = ["upload", "ocr", "gene", "medical", "intervention", "dialogue"]
DEFAULT_QUERY = "基于上述分析，请给出需要跟进的重点。"
HTTP_TIMEOUT = float(os.environ.get("SERVICE_TIMEOUT_SECONDS", "120"))
DIALOGUE_MODE = os.environ.get("DIALOGUE_MODE", "local")
DIALOGUE_MODEL_ID = os.environ.get("DIALOGUE_MODEL_ID")

app = FastAPI(title="Agent Core", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _initial_state(job_id: str) -> Dict[str, object]:
    model_context = {
        "ocr": models_for_role("ocr"),
        "gene": models_for_role("gene"),
        "medical": models_for_role("medical"),
        "intervention": models_for_role("intervention"),
        "dialogue": models_for_role("dialogue"),
    }
    return {
        "job_id": job_id,
        "status": {component: "pending" for component in SERVICE_COMPONENTS},
        "results": {},
        "errors": [],
        "model_context": model_context,
        "created_at": now_iso(),
    }


def _update_state(state: Dict[str, object], component: str, new_status: str, payload: Optional[dict] = None) -> None:
    state["status"][component] = new_status
    if payload is not None:
        state["results"][component] = payload
    save_job_state(state["job_id"], state)


async def _run_ocr_batch(
    job_id: str,
    report_paths: List[Path],
    client: httpx.AsyncClient,
    state: Dict[str, object],
) -> Optional[Dict[str, object]]:
    if not report_paths:
        _update_state(state, "ocr", "skipped", {"available": False, "reports": 0})
        return None

    _update_state(state, "ocr", "running")
    responses: List[OCRResponse] = []
    markdown_parts: List[str] = []
    errors: List[Dict[str, str]] = []

    for report_path in report_paths:
        try:
            result = await call_ocr(job_id, report_path, client)
        except Exception as exc:
            error_payload = {"component": "ocr", "error": str(exc), "file": report_path.name}
            state["errors"].append(error_payload)
            errors.append({"file": report_path.name, "error": str(exc)})
            continue
        responses.append(result)
        markdown_parts.append(result.markdown)

    if not responses:
        _update_state(
            state,
            "ocr",
            "failed",
            {"available": False, "reports": len(report_paths), "errors": errors},
        )
        return None

    combined_markdown = "\n\n".join(markdown_parts).strip()
    summary = {
        "available": True,
        "reports": len(report_paths),
        "succeeded": len(responses),
        "failed": len(report_paths) - len(responses),
        "combined_markdown": combined_markdown,
        "entries": [response.model_dump() for response in responses],
    }
    if errors:
        summary["errors"] = errors
    _update_state(state, "ocr", "succeeded", summary)
    return summary


async def _call_gene(job_id: str, sample_id: str, path: Path, client: httpx.AsyncClient, state: Dict[str, object]) -> GeneAnalysisOutput:
    _update_state(state, "gene", "running")
    try:
        result = await call_gene(job_id, sample_id, path, client)
    except Exception as exc:
        state["errors"].append({"component": "gene", "error": str(exc)})
        _update_state(state, "gene", "failed")
        raise
    _update_state(state, "gene", "succeeded", result.model_dump())
    return result


async def _call_medical(
    job_id: str,
    markdown_text: str,
    source_docs: List[str],
    client: httpx.AsyncClient,
    state: Dict[str, object],
) -> MedicalAnalysisOutput:
    _update_state(state, "medical", "running")
    try:
        result = await call_medical(job_id, markdown_text, source_docs, client)
    except Exception as exc:
        state["errors"].append({"component": "medical", "error": str(exc)})
        _update_state(state, "medical", "failed")
        raise
    _update_state(state, "medical", "succeeded", result.model_dump())
    return result


async def _call_intervention(
    job_id: str,
    gene_summary: GeneAnalysisOutput,
    medical_summary: MedicalAnalysisOutput,
    client: httpx.AsyncClient,
    state: Dict[str, object],
) -> InterventionOutput:
    _update_state(state, "intervention", "running")
    try:
        result = await call_intervention(job_id, gene_summary, medical_summary, client)
    except Exception as exc:
        state["errors"].append({"component": "intervention", "error": str(exc)})
        _update_state(state, "intervention", "failed")
        raise
    _update_state(state, "intervention", "succeeded", result.model_dump())
    return result


async def _call_dialogue(
    job_id: str,
    user_query: str,
    gene_summary: GeneAnalysisOutput,
    medical_summary: MedicalAnalysisOutput,
    intervention_output: InterventionOutput,
    client: httpx.AsyncClient,
    state: Dict[str, object],
    mode: str,
    model_id: Optional[str],
) -> DialogueResponse:
    _update_state(state, "dialogue", "running")
    try:
        result = await call_dialogue(
            job_id,
            user_query,
            gene_summary,
            medical_summary,
            intervention_output,
            client,
            mode=mode,
            model_id=model_id,
        )
    except Exception as exc:
        state["errors"].append({"component": "dialogue", "error": str(exc)})
        _update_state(state, "dialogue", "failed")
        raise
    _update_state(state, "dialogue", "succeeded", result.model_dump())
    return result


@app.post("/pipeline/run")
async def run_pipeline(
    vcf_file: UploadFile = File(...),
    report_files: Optional[List[UploadFile]] = File(default=None),
    notes: str = Form("", description="可选的文本记录"),
    user_query: str = Form(DEFAULT_QUERY),
) -> Dict[str, object]:
    job_id = str(uuid.uuid4())
    state = _initial_state(job_id)
    save_job_state(job_id, state)

    vcf_data = await vcf_file.read()
    if not vcf_data:
        raise HTTPException(status_code=400, detail="VCF 文件为空")
    vcf_path = persist_upload(job_id, f"{job_id}_{vcf_file.filename or 'sample.vcf'}", vcf_data)
    report_paths: List[Path] = []
    source_docs: List[str] = []

    if report_files:
        for idx, upload in enumerate(report_files):
            payload = await upload.read()
            filename = upload.filename or f"report_{idx+1}.bin"
            stored = persist_upload(job_id, f"{job_id}_{filename}", payload)
            report_paths.append(stored)
            source_docs.append(stored.name)
    elif notes.strip():
        source_docs.append("manual_note")

    _update_state(
        state,
        "upload",
        "succeeded",
        {"vcf": vcf_path.name, "reports": [path.name for path in report_paths], "notes_provided": bool(notes.strip())},
    )

    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
        gene_task = asyncio.create_task(_call_gene(job_id, f"sample-{job_id[:8]}", vcf_path, client, state))
        ocr_task = asyncio.create_task(_run_ocr_batch(job_id, report_paths, client, state))

        gene_result = await gene_task
        ocr_result = await ocr_task

        medical_text = notes.strip()
        if ocr_result and ocr_result.get("combined_markdown"):
            medical_text = "\n\n".join(filter(None, [medical_text, ocr_result["combined_markdown"]])).strip()
        if not medical_text:
            medical_text = "未提供结构化报告。"

        medical_result = await _call_medical(job_id, medical_text, source_docs, client, state)
        intervention_output = await _call_intervention(job_id, gene_result, medical_result, client, state)
        dialogue_result = await _call_dialogue(
            job_id,
            user_query,
            gene_result,
            medical_result,
            intervention_output,
            client,
            state,
            DIALOGUE_MODE,
            DIALOGUE_MODEL_ID,
        )

    append_run_summary(
        {
            "job_id": job_id,
            "status": state["status"],
            "model_context": state["model_context"],
            "user_query": user_query,
        },
    )
    return {"job_id": job_id, "status": state["status"], "results": state["results"]}


@app.get("/pipeline/{job_id}")
def get_pipeline(job_id: str):
    try:
        return read_job_state(job_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.get("/health")
def health():
    return {
        "status": "ok",
        "components": SERVICE_COMPONENTS,
        "version": "0.1.0",
        "inline_mode": os.environ.get("INLINE_SERVICES", "false").lower() == "true",
    }


@app.get("/ready")
async def ready():
    """Readiness probe - checks if all downstream services are available."""
    from agent_core.clients import INLINE_SERVICES, SERVICE_URLS
    
    if INLINE_SERVICES:
        return {"status": "ready", "mode": "inline"}
    
    checks = {}
    async with httpx.AsyncClient(timeout=5.0) as client:
        for service, url in SERVICE_URLS.items():
            try:
                resp = await client.get(f"{url}/health")
                checks[service] = resp.status_code == 200
            except Exception:
                checks[service] = False
    
    all_ready = all(checks.values())
    return {
        "status": "ready" if all_ready else "not_ready",
        "mode": "distributed",
        "services": checks,
    }
