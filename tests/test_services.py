"""Unit tests for individual services."""

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# Set environment variables before importing
os.environ.setdefault("INLINE_SERVICES", "true")
os.environ.setdefault("OCR_ENGINE", "dots.ocr")
os.environ.setdefault("DIALOGUE_MODEL_ID", "Qwen3-Max")
os.environ.setdefault("DIALOGUE_MODE", "local")

SAMPLES = ROOT / "demo" / "samples"


class TestOCRService:
    """Tests for OCR service."""

    @pytest.fixture
    def client(self):
        from services.ocr import app
        return TestClient(app)

    def test_health_endpoint(self, client):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert "engine" in data

    def test_ocr_text_file(self, client):
        sample_file = SAMPLES / "sample_report_1.txt"
        with open(sample_file, "rb") as f:
            response = client.post(
                "/ocr",
                files={"file": ("report.txt", f, "text/plain")},
                params={"job_id": "test-ocr-001"},
            )
        assert response.status_code == 200
        data = response.json()
        assert data["job_id"] == "test-ocr-001"
        assert data["status"] == "succeeded"
        assert "markdown" in data
        assert data["avg_confidence"] > 0


class TestGeneService:
    """Tests for Gene service."""

    @pytest.fixture
    def client(self):
        from services.gene import app
        return TestClient(app)

    def test_health_endpoint(self, client):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert "model_stack" in data

    def test_gene_analysis(self, client):
        sample_file = SAMPLES / "sample_vcf_1.vcf"
        with open(sample_file, "rb") as f:
            response = client.post(
                "/gene",
                files={"file": ("sample.vcf", f, "text/plain")},
                params={"job_id": "test-gene-001", "sample_id": "sample-001"},
            )
        assert response.status_code == 200
        data = response.json()
        assert data["sample_id"] == "sample-001"
        assert "variants" in data
        assert "model_stack" in data
        assert "score_sources" in data


class TestMedicalService:
    """Tests for Medical service."""

    @pytest.fixture
    def client(self):
        from services.medical import app
        return TestClient(app)

    def test_health_endpoint(self, client):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"

    def test_medical_analysis(self, client):
        response = client.post(
            "/medical",
            json={
                "markdown": "血糖: 8.2 mmol/L\n血压: 140 mmHg",
                "patient_id": "test-patient",
                "source_docs": ["report.txt"],
                "job_id": "test-medical-001",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["patient_id"] == "test-patient"
        assert "observations" in data
        assert "diagnoses" in data
        assert "model_stack" in data


class TestInterventionService:
    """Tests for Intervention service."""

    @pytest.fixture
    def client(self):
        from services.intervention import app
        return TestClient(app)

    def test_health_endpoint(self, client):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"

    def test_intervention_generation(self, client):
        gene_summary = {
            "sample_id": "sample-001",
            "reference_genome": "GRCh38",
            "variants": [
                {
                    "gene": "TP53",
                    "variant_id": "chr1:1234567A>G",
                    "impact_level": "high",
                    "score": 0.9,
                    "summary": "高风险变异",
                    "score_sources": ["CADD v1.7"],
                    "evidence_refs": ["pathogenic"],
                }
            ],
            "generated_at": "2025-01-01T00:00:00Z",
            "model_stack": ["EVEscape", "CADD"],
            "tool_versions": {"cadd": "v1.7"},
            "mode": "default",
            "score_sources": ["CADD v1.7"],
        }
        medical_summary = {
            "patient_id": "test-patient",
            "observations": [
                {
                    "name": "血糖",
                    "value": 8.2,
                    "unit": "mmol/L",
                    "is_abnormal": True,
                    "confidence": "high",
                    "source": "ocr",
                }
            ],
            "diagnoses": [
                {"name": "2 型糖尿病风险", "severity": "high", "reason": "血糖偏高"}
            ],
            "generated_at": "2025-01-01T00:00:00Z",
            "model_stack": ["ClinicalBERT"],
            "source_docs": ["report.txt"],
            "mode": "default",
        }
        response = client.post(
            "/intervention",
            json={
                "gene_summary": gene_summary,
                "medical_summary": medical_summary,
                "job_id": "test-intervention-001",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert "interventions" in data
        assert len(data["interventions"]) >= 3
        assert "model_stack" in data


class TestDialogueService:
    """Tests for Dialogue service."""

    @pytest.fixture
    def client(self):
        from services.dialogue import app
        return TestClient(app)

    def test_health_endpoint(self, client):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert "model_id" in data

    def test_dialogue_generation(self, client):
        gene_summary = {
            "sample_id": "sample-001",
            "reference_genome": "GRCh38",
            "variants": [],
            "generated_at": "2025-01-01T00:00:00Z",
            "model_stack": ["EVEscape"],
            "tool_versions": {},
            "mode": "default",
            "score_sources": [],
        }
        medical_summary = {
            "patient_id": "test-patient",
            "observations": [],
            "diagnoses": [],
            "generated_at": "2025-01-01T00:00:00Z",
            "model_stack": ["ClinicalBERT"],
            "source_docs": [],
            "mode": "default",
        }
        intervention_output = {
            "interventions": [
                {
                    "category": "lifestyle",
                    "recommendation_text": "建议保持健康生活方式",
                    "priority": "medium",
                    "reason": "一般建议",
                    "risk_flag": "low",
                    "evidence_refs": [],
                }
            ],
            "retrieval_refs": [],
            "generated_at": "2025-01-01T00:00:00Z",
            "model_stack": ["MedAlpaca"],
            "mode": "default",
        }
        response = client.post(
            "/chat",
            json={
                "user_query": "请给我健康建议",
                "gene_summary": gene_summary,
                "medical_summary": medical_summary,
                "intervention_output": intervention_output,
                "job_id": "test-dialogue-001",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert "reply" in data
        assert "仅供测试，不构成医疗建议" in data["reply"]
        assert "risk_level" in data
        assert "model_id" in data


class TestAgentCoreHealth:
    """Tests for Agent Core health endpoint."""

    @pytest.fixture
    def client(self):
        from agent_core.app import app
        return TestClient(app)

    def test_health_endpoint(self, client):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert "components" in data
