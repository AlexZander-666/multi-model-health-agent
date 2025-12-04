import os
import textwrap

from shared.logs import log_service_event
from shared.schemas import DialogueResponse, GeneAnalysisOutput, InterventionOutput, MedicalAnalysisOutput
from shared.utils import now_iso

DISCLAIMER = "以上内容仅供测试，不构成医疗建议。"


def _risk_level(medical_summary: MedicalAnalysisOutput, intervention_output: InterventionOutput) -> str:
    if any(item.priority == "high" for item in intervention_output.interventions):
        return "high"
    if medical_summary.diagnoses and medical_summary.diagnoses[0].severity in {"high", "critical"}:
        return "high"
    return "medium"


def _compose_context(gene_summary: GeneAnalysisOutput, medical_summary: MedicalAnalysisOutput) -> str:
    sections = []
    if gene_summary.variants:
        sections.append(
            "基因总结：" + "; ".join(f"{variant.gene}({variant.impact_level})" for variant in gene_summary.variants[:3])
        )
    if medical_summary.diagnoses:
        sections.append("医疗诊断：" + "; ".join(d.name for d in medical_summary.diagnoses))
    return "；".join(sections)


def run_dialogue(
    job_id: str,
    user_query: str,
    gene_summary: GeneAnalysisOutput,
    medical_summary: MedicalAnalysisOutput,
    intervention_output: InterventionOutput,
    model_id: str,
    mode: str = "local",
) -> DialogueResponse:
    context = _compose_context(gene_summary, medical_summary)
    recommendation = intervention_output.interventions[0].recommendation_text if intervention_output.interventions else ""
    reply = textwrap.dedent(
        f"""
        您的问题：“{user_query}”
        {context}
        重点建议：{recommendation}
        {DISCLAIMER}
        """
    ).strip()
    latency_ms = int(os.environ.get("DIALOGUE_LATENCY_MS", "2500"))
    response = DialogueResponse(
        reply=reply,
        risk_level=_risk_level(medical_summary, intervention_output),
        context_meta={"model_stack": ",".join(gene_summary.model_stack + medical_summary.model_stack)},
        model_id=model_id,
        mode=mode,
        latency_ms=latency_ms,
    )
    log_service_event(
        "dialogue",
        {
            "job_id": job_id,
            "mode": mode,
            "model_id": model_id,
            "latency_ms": latency_ms,
            "generated_at": now_iso(),
        },
    )
    return response
