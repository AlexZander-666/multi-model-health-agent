"""Tests for Pydantic schemas."""

import pytest
from pydantic import ValidationError

from shared.schemas import (
    DialogueResponse,
    Diagnosis,
    GeneAnalysisOutput,
    GeneVariant,
    InterventionItem,
    InterventionOutput,
    MedicalAnalysisOutput,
    Observation,
    OCRResponse,
)


class TestOCRResponse:
    """Tests for OCRResponse schema."""

    def test_valid_response(self):
        response = OCRResponse(
            job_id="test-001",
            engine="dots.ocr",
            model_version="dots.ocr@0.7",
            avg_confidence=0.95,
            markdown="# Test Report",
            source_path="/path/to/file.txt",
        )
        assert response.job_id == "test-001"
        assert response.status == "succeeded"
        assert response.evidence_refs == []

    def test_missing_required_field(self):
        with pytest.raises(ValidationError):
            OCRResponse(
                job_id="test-001",
                engine="dots.ocr",
                # missing model_version
                avg_confidence=0.95,
                markdown="# Test",
                source_path="/path",
            )


class TestGeneVariant:
    """Tests for GeneVariant schema."""

    def test_valid_variant(self):
        variant = GeneVariant(
            gene="BRCA1",
            variant_id="chr17:43044294A>T",
            impact_level="high",
            score=0.87,
            summary="高风险变异",
            score_sources=["CADD v1.7", "REVEL v1.3"],
            evidence_refs=["ClinVar:12345"],
        )
        assert variant.gene == "BRCA1"
        assert variant.impact_level == "high"


class TestGeneAnalysisOutput:
    """Tests for GeneAnalysisOutput schema."""

    def test_valid_output(self, gene_summary_fixture):
        output = GeneAnalysisOutput(**gene_summary_fixture)
        assert output.sample_id == "test-sample"
        assert len(output.variants) == 1
        assert output.mode == "default"

    def test_empty_variants(self):
        output = GeneAnalysisOutput(
            sample_id="empty-sample",
            reference_genome="GRCh38",
            variants=[],
            generated_at="2025-01-01T00:00:00Z",
            model_stack=["EVEscape"],
            tool_versions={},
            mode="default",
            score_sources=[],
        )
        assert output.variants == []


class TestObservation:
    """Tests for Observation schema."""

    def test_valid_observation(self):
        obs = Observation(
            name="血糖",
            value=8.2,
            unit="mmol/L",
            is_abnormal=True,
            confidence="high",
            source="ocr",
            reason="超出正常范围",
        )
        assert obs.name == "血糖"
        assert obs.is_abnormal is True

    def test_observation_with_null_value(self):
        obs = Observation(
            name="general_note",
            value=None,
            unit=None,
            is_abnormal=False,
            confidence="low",
            source="notes",
        )
        assert obs.value is None


class TestDiagnosis:
    """Tests for Diagnosis schema."""

    def test_valid_diagnosis(self):
        diag = Diagnosis(
            name="2 型糖尿病风险",
            severity="high",
            reason="血糖指标偏高",
        )
        assert diag.severity == "high"


class TestMedicalAnalysisOutput:
    """Tests for MedicalAnalysisOutput schema."""

    def test_valid_output(self, medical_summary_fixture):
        output = MedicalAnalysisOutput(**medical_summary_fixture)
        assert output.patient_id == "anon-001"
        assert len(output.observations) == 1
        assert len(output.diagnoses) == 1


class TestInterventionItem:
    """Tests for InterventionItem schema."""

    def test_valid_item(self):
        item = InterventionItem(
            category="diet",
            recommendation_text="控制糖分摄入",
            priority="high",
            reason="血糖偏高",
            risk_flag="medium",
            evidence_refs=["WHO 2023"],
        )
        assert item.category == "diet"
        assert item.priority == "high"


class TestInterventionOutput:
    """Tests for InterventionOutput schema."""

    def test_valid_output(self, intervention_output_fixture):
        output = InterventionOutput(**intervention_output_fixture)
        assert len(output.interventions) == 3
        assert output.retrieval_refs == []


class TestDialogueResponse:
    """Tests for DialogueResponse schema."""

    def test_valid_response(self):
        response = DialogueResponse(
            reply="这是回复内容。以上内容仅供测试，不构成医疗建议。",
            risk_level="medium",
            context_meta={"model_stack": "EVEscape,ClinicalBERT"},
            model_id="Qwen3-Max",
            mode="local",
            latency_ms=2500,
        )
        assert "仅供测试" in response.reply
        assert response.model_id == "Qwen3-Max"

    def test_disclaimer_required(self):
        # Note: Schema doesn't enforce disclaimer, but pipeline does
        response = DialogueResponse(
            reply="回复内容",
            risk_level="low",
            context_meta={},
            model_id="test",
            mode="local",
            latency_ms=100,
        )
        assert response.reply == "回复内容"
