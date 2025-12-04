import os
import re
from typing import Dict, List, Tuple

from shared.logs import log_service_event
from shared.schemas import Diagnosis, MedicalAnalysisOutput, Observation
from shared.utils import now_iso

OBSERVATION_NORMALS: Dict[str, Tuple[float, float]] = {
    "血糖": (3.9, 6.1),
    "血压": (80, 130),
    "体温": (36.0, 37.3),
}


def _detect_observations(markdown_text: str) -> List[Observation]:
    observations: List[Observation] = []
    pattern = re.compile(r"([A-Za-z\u4e00-\u9fa5]+)[：:]\s*([0-9.]+)\s*([A-Za-z%/]+)?")
    for match in pattern.finditer(markdown_text):
        name = match.group(1)
        value = float(match.group(2))
        unit = match.group(3)
        lower, upper = OBSERVATION_NORMALS.get(name, (0, 0))
        is_abnormal = False
        reason = None
        if upper:
            if value < lower or value > upper:
                is_abnormal = True
                reason = f"{name} 超出正常区间 ({lower}-{upper})"
        observations.append(
            Observation(
                name=name,
                value=value,
                unit=unit,
                is_abnormal=is_abnormal,
                confidence="high" if is_abnormal else "medium",
                source="ocr",
                reason=reason,
            ),
        )
    if not observations:
        observations.append(
            Observation(
                name="general_note",
                value=None,
                unit=None,
                is_abnormal=False,
                confidence="low",
                source="notes",
                reason="未检测到结构化指标",
            ),
        )
    return observations


def _diagnose(markdown_text: str, observations: List[Observation]) -> List[Diagnosis]:
    diagnoses: List[Diagnosis] = []
    lowered = markdown_text.lower()
    if "糖" in markdown_text and any(obs.name == "血糖" and obs.is_abnormal for obs in observations):
        diagnoses.append(Diagnosis(name="2 型糖尿病风险", severity="high", reason="血糖指标偏高"))
    if "头痛" in markdown_text:
        diagnoses.append(Diagnosis(name="头痛需随访", severity="medium", reason="用户主诉头痛信息"))
    if not diagnoses:
        diagnoses.append(Diagnosis(name="一般随访", severity="low", reason="未检测到高危关键词"))
    return diagnoses


def run_medical(
    job_id: str,
    markdown_text: str,
    patient_id: str,
    source_docs: List[str],
    mode: str = "default",
) -> MedicalAnalysisOutput:
    model_stack = [s.strip() for s in os.environ.get("MEDICAL_MODEL_STACK", "ClinicalBERT,BioMedLM").split(",")]
    observations = _detect_observations(markdown_text)
    diagnoses = _diagnose(markdown_text, observations)
    generated_at = now_iso()
    output = MedicalAnalysisOutput(
        patient_id=patient_id,
        observations=observations,
        diagnoses=diagnoses,
        generated_at=generated_at,
        model_stack=model_stack,
        source_docs=source_docs,
        mode=mode,
    )
    log_service_event(
        "medical",
        {
            "job_id": job_id,
            "observation_count": len(observations),
            "diagnosis_count": len(diagnoses),
            "mode": mode,
            "model_stack": model_stack,
            "generated_at": generated_at,
        },
    )
    return output
