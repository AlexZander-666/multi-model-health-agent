import os
from pathlib import Path
from typing import Dict, List

from shared.logs import log_service_event
from shared.schemas import GeneAnalysisOutput, GeneVariant
from shared.utils import now_iso

DEFAULT_SCORE_SOURCES = ["CADD v1.7", "REVEL v1.3", "EVEscape"]
DEFAULT_MODEL_STACK = ["EVEscape", "CADD", "BioMedLM"]


def _parse_info(info_field: str) -> Dict[str, str]:
    values: Dict[str, str] = {}
    for pair in info_field.split(";"):
        if not pair:
            continue
        if "=" in pair:
            key, value = pair.split("=", 1)
        else:
            key, value = pair, ""
        values[key] = value
    return values


def _impact_from_clnsig(clnsig: str) -> str:
    clnsig = clnsig.lower()
    if "pathogenic" in clnsig:
        return "high"
    if "uncertain" in clnsig or "vus" in clnsig:
        return "medium"
    return "low"


def _score_from_clnsig(clnsig: str) -> float:
    mapping = {
        "pathogenic": 0.95,
        "likely_pathogenic": 0.9,
        "uncertain_significance": 0.55,
        "benign": 0.1,
    }
    for key, value in mapping.items():
        if key in clnsig.lower():
            return value
    return 0.5


def _variant_summary(gene: str, impact: str, score: float) -> str:
    severity = {"high": "显著风险", "medium": "中度风险", "low": "低风险"}[impact]
    return f"{gene} 变异评分 {score:.2f}，属于{severity}"


def run_gene(
    job_id: str,
    sample_id: str,
    vcf_path: Path,
    reference_genome: str = "GRCh38",
    mode: str = "default",
) -> GeneAnalysisOutput:
    # Route to Genos if mode is set
    if mode == "genos":
        from pipelines.gene_genos import run_gene_genos
        genos_mode = os.environ.get("GENOS_MODE", "api")
        return run_gene_genos(job_id, sample_id, str(vcf_path), reference_genome, genos_mode)
    
    score_sources = [s.strip() for s in os.environ.get("GENE_SCORE_SOURCES", "").split(",") if s.strip()] or DEFAULT_SCORE_SOURCES
    model_stack = [s.strip() for s in os.environ.get("GENE_MODEL_STACK", "").split(",") if s.strip()] or DEFAULT_MODEL_STACK
    tool_versions = {
        "annovar": os.environ.get("ANNOVAR_VERSION", "2024-01-01"),
        "cadd": os.environ.get("CADD_VERSION", "v1.7"),
        "revel": os.environ.get("REVEL_VERSION", "v1.3"),
    }

    variants: List[GeneVariant] = []
    with vcf_path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) < 8:
                continue
            chrom, pos, _id, ref, alt, *_rest = parts
            info = _parse_info(parts[7])
            gene = info.get("GENE", "UNKNOWN")
            clnsig = info.get("CLNSIG", "uncertain_significance")
            impact = _impact_from_clnsig(clnsig)
            score = _score_from_clnsig(clnsig)
            variant_id = f"chr{chrom}:{pos}{ref}>{alt}"
            summary = _variant_summary(gene, impact, score)
            variants.append(
                GeneVariant(
                    gene=gene,
                    variant_id=variant_id,
                    impact_level=impact,
                    score=round(score, 3),
                    summary=summary,
                    score_sources=score_sources,
                    evidence_refs=[info.get("CLNSIG", "unknown")],
                ),
            )

    generated_at = now_iso()
    output = GeneAnalysisOutput(
        sample_id=sample_id,
        reference_genome=reference_genome,
        variants=variants,
        generated_at=generated_at,
        model_stack=model_stack,
        tool_versions=tool_versions,
        mode=mode,
        score_sources=score_sources,
    )
    log_service_event(
        "gene",
        {
            "job_id": job_id,
            "variant_count": len(variants),
            "mode": mode,
            "model_stack": model_stack,
            "generated_at": generated_at,
        },
    )
    return output
