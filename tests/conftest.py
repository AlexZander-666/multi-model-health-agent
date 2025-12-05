"""Pytest configuration and shared fixtures."""

import os
import sys
from pathlib import Path

import pytest

# Add project root to path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# Set default environment variables for testing
os.environ.setdefault("INLINE_SERVICES", "true")
os.environ.setdefault("OCR_ENGINE", "dots.ocr")
os.environ.setdefault("OCR_MODEL_VERSION", "dots.ocr@0.7")
os.environ.setdefault("DIALOGUE_MODEL_ID", "Qwen3-Max")
os.environ.setdefault("DIALOGUE_MODE", "local")
os.environ.setdefault("GENE_MODE", "default")
os.environ.setdefault("REFERENCE_GENOME", "GRCh38")
os.environ.setdefault("PII_SALT", "test-salt-do-not-use-in-production")

SAMPLES_DIR = ROOT / "demo" / "samples"


@pytest.fixture
def sample_vcf_path() -> Path:
    """Return path to sample VCF file."""
    return SAMPLES_DIR / "sample_vcf_1.vcf"


@pytest.fixture
def sample_report_path() -> Path:
    """Return path to sample report file."""
    return SAMPLES_DIR / "sample_report_1.txt"


@pytest.fixture
def sample_vcf_bytes(sample_vcf_path) -> bytes:
    """Return sample VCF file contents."""
    return sample_vcf_path.read_bytes()


@pytest.fixture
def sample_report_bytes(sample_report_path) -> bytes:
    """Return sample report file contents."""
    return sample_report_path.read_bytes()


@pytest.fixture
def gene_summary_fixture() -> dict:
    """Return a sample gene analysis output."""
    return {
        "sample_id": "test-sample",
        "reference_genome": "GRCh38",
        "variants": [
            {
                "gene": "TP53",
                "variant_id": "chr1:1234567A>G",
                "impact_level": "high",
                "score": 0.9,
                "summary": "高风险变异",
                "score_sources": ["CADD v1.7", "REVEL v1.3"],
                "evidence_refs": ["Likely_pathogenic"],
            }
        ],
        "generated_at": "2025-01-01T00:00:00Z",
        "model_stack": ["EVEscape", "CADD", "BioMedLM"],
        "tool_versions": {"annovar": "2024-01-01", "cadd": "v1.7"},
        "mode": "default",
        "score_sources": ["CADD v1.7", "REVEL v1.3", "EVEscape"],
    }


@pytest.fixture
def medical_summary_fixture() -> dict:
    """Return a sample medical analysis output."""
    return {
        "patient_id": "anon-001",
        "observations": [
            {
                "name": "血糖",
                "value": 8.2,
                "unit": "mmol/L",
                "is_abnormal": True,
                "confidence": "high",
                "source": "ocr",
                "reason": "血糖 超出正常区间 (3.9-6.1)",
            }
        ],
        "diagnoses": [
            {"name": "2 型糖尿病风险", "severity": "high", "reason": "血糖指标偏高"}
        ],
        "generated_at": "2025-01-01T00:00:00Z",
        "model_stack": ["ClinicalBERT", "BioMedLM"],
        "source_docs": ["report.txt"],
        "mode": "default",
    }


@pytest.fixture
def intervention_output_fixture() -> dict:
    """Return a sample intervention output."""
    return {
        "interventions": [
            {
                "category": "screening",
                "recommendation_text": "建议进行定期基因筛查",
                "priority": "high",
                "reason": "基因变异提示潜在风险",
                "risk_flag": "high",
                "evidence_refs": ["CADD v1.7"],
            },
            {
                "category": "lifestyle",
                "recommendation_text": "建议控制饮食并增加运动",
                "priority": "medium",
                "reason": "血糖偏高",
                "risk_flag": "medium",
                "evidence_refs": ["WHO Lifestyle 2023"],
            },
            {
                "category": "follow_up",
                "recommendation_text": "安排随访评估",
                "priority": "medium",
                "reason": "需要验证干预效果",
                "risk_flag": "low",
                "evidence_refs": ["Local Clinical Pathway"],
            },
        ],
        "retrieval_refs": [],
        "generated_at": "2025-01-01T00:00:00Z",
        "model_stack": ["MedAlpaca 7B", "BioMedLM"],
        "mode": "default",
    }
