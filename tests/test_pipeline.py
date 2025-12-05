import os
import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))

os.environ.setdefault("INLINE_SERVICES", "true")
os.environ.setdefault("OCR_ENGINE", "dots.ocr")
os.environ.setdefault("DIALOGUE_MODEL_ID", "Qwen3-Max")
os.environ.setdefault("DIALOGUE_MODE", "local")

from agent_core.app import app  # noqa: E402

client = TestClient(app)
SAMPLES = Path(__file__).resolve().parent.parent / "demo" / "samples"


def _sample_vcf_bytes() -> bytes:
    return (SAMPLES / "sample_vcf_1.vcf").read_bytes()


def _sample_report_bytes() -> bytes:
    return (SAMPLES / "sample_report_1.txt").read_bytes()


def _sample_report_bytes_alt() -> bytes:
    return (SAMPLES / "sample_report_2.txt").read_bytes()


def test_full_pipeline_generates_expected_structure():
    files = [
        ("vcf_file", ("sample.vcf", _sample_vcf_bytes(), "text/plain")),
        ("report_files", ("report.txt", _sample_report_bytes(), "text/plain")),
        ("report_files", ("report2.txt", _sample_report_bytes_alt(), "text/plain")),
    ]
    data = {"notes": "血糖: 8.2 mmol/L", "user_query": "请告诉我风险"}
    response = client.post("/pipeline/run", files=files, data=data)
    assert response.status_code == 200
    payload = response.json()
    job_id = payload["job_id"]
    statuses = payload["status"]
    assert statuses["gene"] == "succeeded"
    assert statuses["medical"] == "succeeded"
    assert statuses["dialogue"] == "succeeded"

    dialogue = payload["results"]["dialogue"]
    assert "仅供测试，不构成医疗建议" in dialogue["reply"]
    assert dialogue["model_id"] == "Qwen3-Max"
    assert dialogue["mode"] == "local"

    ocr_result = payload["results"]["ocr"]
    assert ocr_result["reports"] == 2
    assert ocr_result["succeeded"] == 2
    assert len(ocr_result["entries"]) == 2
    assert "血压" in ocr_result["combined_markdown"]
    medical_sources = payload["results"]["medical"]["source_docs"]
    assert len(medical_sources) == 2

    detail_response = client.get(f"/pipeline/{job_id}")
    assert detail_response.status_code == 200
    detail = detail_response.json()
    assert detail["job_id"] == job_id
    assert "gene" in detail["results"]
    assert detail["results"]["gene"]["score_sources"]


def test_pipeline_without_report_skips_ocr():
    files = [("vcf_file", ("sample.vcf", _sample_vcf_bytes(), "text/plain"))]
    response = client.post("/pipeline/run", files=files, data={"notes": "", "user_query": "hi"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"]["ocr"] == "skipped"
