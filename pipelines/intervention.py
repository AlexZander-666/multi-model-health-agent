import os
from typing import List

from shared.logs import log_service_event
from shared.schemas import GeneAnalysisOutput, InterventionItem, InterventionOutput, MedicalAnalysisOutput
from shared.utils import now_iso

DEFAULT_MODEL_STACK = ["MedAlpaca 7B", "BioMedLM"]


def _top_gene_summary(gene_summary: GeneAnalysisOutput) -> str:
    if not gene_summary.variants:
        return "基因信息不足"
    variant = max(gene_summary.variants, key=lambda item: item.score)
    return f"{variant.gene} 变异（{variant.impact_level}，评分 {variant.score:.2f}）"


def _primary_diagnosis(med_summary: MedicalAnalysisOutput) -> str:
    if not med_summary.diagnoses:
        return "未检测到诊断"
    return f"{med_summary.diagnoses[0].name}（{med_summary.diagnoses[0].severity}）"


def run_intervention(
    job_id: str,
    gene_summary: GeneAnalysisOutput,
    medical_summary: MedicalAnalysisOutput,
    mode: str = "default",
) -> InterventionOutput:
    model_stack = [s.strip() for s in os.environ.get("INTERVENTION_MODEL_STACK", "MedAlpaca 7B,BioMedLM").split(",")]
    top_gene = _top_gene_summary(gene_summary)
    diag = _primary_diagnosis(medical_summary)

    interventions: List[InterventionItem] = [
        InterventionItem(
            category="screening",
            recommendation_text=f"针对 {top_gene} 建议进行每 6 个月一次的目标基因筛查。",
            priority="high",
            reason="基因变异提示潜在风险，需要持续监控。",
            risk_flag="high",
            evidence_refs=gene_summary.score_sources,
        ),
        InterventionItem(
            category="lifestyle",
            recommendation_text=f"结合 {diag}，建议控制精制糖摄入并增加每周 150 分钟的中等强度运动。",
            priority="medium",
            reason="血糖与头痛信息提示代谢与压力因素。",
            risk_flag="medium",
            evidence_refs=["WHO Lifestyle 2023"],
        ),
        InterventionItem(
            category="follow_up",
            recommendation_text="安排 4 周后的随访评估药物依从性与血糖记录。",
            priority="medium",
            reason="需要验证干预执行情况并更新诊断。",
            risk_flag="low",
            evidence_refs=["Local Clinical Pathway"],
        ),
    ]

    generated_at = now_iso()
    output = InterventionOutput(
        interventions=interventions,
        retrieval_refs=[],
        generated_at=generated_at,
        model_stack=model_stack or DEFAULT_MODEL_STACK,
        mode=mode,
    )
    log_service_event(
        "intervention",
        {
            "job_id": job_id,
            "intervention_count": len(interventions),
            "mode": mode,
            "model_stack": model_stack,
            "generated_at": generated_at,
        },
    )
    return output
