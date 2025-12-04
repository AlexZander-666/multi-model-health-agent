from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class OCRResponse(BaseModel):
    job_id: str
    engine: str
    model_version: str
    avg_confidence: float
    markdown: str
    status: str = "succeeded"
    source_path: str
    evidence_refs: List[str] = Field(default_factory=list)


class GeneVariant(BaseModel):
    gene: str
    variant_id: str
    impact_level: str
    score: float
    summary: str
    score_sources: List[str]
    evidence_refs: List[str] = Field(default_factory=list)


class GeneAnalysisOutput(BaseModel):
    sample_id: str
    reference_genome: str
    variants: List[GeneVariant]
    generated_at: str
    model_stack: List[str]
    tool_versions: Dict[str, str]
    mode: str
    score_sources: List[str]


class Observation(BaseModel):
    name: str
    value: Optional[float]
    unit: Optional[str]
    is_abnormal: bool
    confidence: str
    source: str
    reason: Optional[str] = None


class Diagnosis(BaseModel):
    name: str
    severity: str
    reason: str


class MedicalAnalysisOutput(BaseModel):
    patient_id: str
    observations: List[Observation]
    diagnoses: List[Diagnosis]
    generated_at: str
    model_stack: List[str]
    source_docs: List[str]
    mode: str


class InterventionItem(BaseModel):
    category: str
    recommendation_text: str
    priority: str
    reason: str
    risk_flag: str
    evidence_refs: List[str]


class InterventionOutput(BaseModel):
    interventions: List[InterventionItem]
    retrieval_refs: List[str]
    generated_at: str
    model_stack: List[str]
    mode: str


class DialogueResponse(BaseModel):
    reply: str
    risk_level: str
    context_meta: Dict[str, str]
    model_id: str
    mode: str
    latency_ms: int
