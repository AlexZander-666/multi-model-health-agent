"""
Genos-1.2B integration for gene variant analysis.
Supports both local inference and cloud API modes.
"""
import os
from datetime import datetime, timezone
from typing import Literal

from shared.schemas import GeneAnalysisOutput, GeneVariant
from shared.logs import log_step


def run_gene_genos(
    job_id: str,
    sample_id: str,
    vcf_path: str,
    reference_genome: str = "GRCh38",
    mode: Literal["local", "api"] = "api",
) -> GeneAnalysisOutput:
    """
    Run gene analysis using Genos-1.2B model.
    
    Args:
        job_id: Unique job identifier
        sample_id: Sample identifier
        vcf_path: Path to VCF file
        reference_genome: Reference genome version (GRCh37/GRCh38)
        mode: "api" for cloud API, "local" for local inference
    
    Returns:
        GeneAnalysisOutput with Genos predictions
    """
    log_step(job_id, "gene_genos", "start", {"mode": mode, "reference": reference_genome})
    
    if mode == "api":
        return _run_genos_api(job_id, sample_id, vcf_path, reference_genome)
    else:
        return _run_genos_local(job_id, sample_id, vcf_path, reference_genome)


def _run_genos_api(job_id: str, sample_id: str, vcf_path: str, reference_genome: str) -> GeneAnalysisOutput:
    """Use Genos cloud API via genos-client SDK."""
    try:
        from genos import create_client
    except ImportError:
        raise RuntimeError("genos-client not installed. Run: pip install genos-client")
    
    api_token = os.environ.get("GENOS_API_TOKEN")
    if not api_token:
        raise ValueError("GENOS_API_TOKEN environment variable not set")
    
    client = create_client(token=api_token)
    
    # Parse VCF and call Genos API for each variant
    variants = _parse_vcf(vcf_path)
    predictions = []
    
    for variant in variants:
        result = client.variant_predict(
            reference_genome.lower(),  # "hg19" or "hg38"
            variant["chrom"],
            variant["pos"],
            variant["ref"],
            variant["alt"]
        )
        predictions.append({
            "variant": result["result"]["variant"],
            "prediction": result["result"]["prediction"],
            "score_pathogenic": result["result"]["score_Pathogenic"],
            "score_benign": result["result"]["score_Benign"],
        })
    
    log_step(job_id, "gene_genos", "api_complete", {"variant_count": len(predictions)})
    
    # Convert to GeneVariant schema
    gene_variants = [
        GeneVariant(
            gene=p.get("gene", "UNKNOWN"),
            variant_id=p["variant"],
            impact_level=_classify_impact(p.get("score_pathogenic", 0.0)),
            score=p.get("score_pathogenic", 0.0),
            summary=f"Genos prediction: {p['prediction']}",
            score_sources=["Genos-1.2B via DCS Cloud"],
            evidence_refs=[],
        )
        for p in predictions
    ]
    
    return GeneAnalysisOutput(
        sample_id=sample_id,
        reference_genome=reference_genome,
        variants=gene_variants,
        generated_at=datetime.now(timezone.utc).isoformat(),
        model_stack=["Genos-1.2B-API"],
        score_sources=["Genos-1.2B via DCS Cloud"],
        mode="genos_api",
        tool_versions={"genos_client": "latest"},
    )


def _run_genos_local(job_id: str, sample_id: str, vcf_path: str, reference_genome: str) -> GeneAnalysisOutput:
    """Use local Genos model inference."""
    try:
        import torch
        from transformers import AutoModel, AutoTokenizer
    except ImportError:
        raise RuntimeError("transformers and torch required for local mode")
    
    model_path = os.environ.get("GENOS_MODEL_PATH", "models/Genos-1.2B")
    
    # Load model (cache in memory for subsequent calls)
    if not hasattr(_run_genos_local, "_model"):
        log_step(job_id, "gene_genos", "loading_model", {"path": model_path})
        _run_genos_local._model = AutoModel.from_pretrained(
            model_path,
            trust_remote_code=True,
            torch_dtype=torch.float16,
            device_map="auto"
        )
        _run_genos_local._tokenizer = AutoTokenizer.from_pretrained(model_path, trust_remote_code=True)
    
    model = _run_genos_local._model
    tokenizer = _run_genos_local._tokenizer
    
    # Parse VCF and extract sequences around variants
    variants = _parse_vcf(vcf_path)
    predictions = []
    
    for variant in variants:
        # Extract reference and variant sequences (implement based on Genos requirements)
        ref_seq = _extract_sequence(variant, reference_genome, window=1024)
        
        # Get embedding
        inputs = tokenizer(ref_seq, return_tensors="pt", padding=True, truncation=True, max_length=2048)
        # Move inputs to the same device as the model
        inputs = {k: v.to(model.device) for k, v in inputs.items()}
        with torch.no_grad():
            outputs = model(**inputs)
            embedding = outputs.last_hidden_state.mean(dim=1).cpu().numpy()
        
        # Placeholder: Add variant effect prediction logic
        # For now, use embedding norm as a proxy score (real implementation needs classification head)
        import numpy as np
        proxy_score = float(np.linalg.norm(embedding)) / 100.0  # Normalize to 0-1 range
        proxy_score = min(max(proxy_score, 0.0), 1.0)
        
        variant_id = f"{variant['chrom']}:{variant['pos']}:{variant['ref']}>{variant['alt']}"
        predictions.append(
            GeneVariant(
                gene=variant.get("gene", "UNKNOWN"),
                variant_id=variant_id,
                impact_level=_classify_impact(proxy_score),
                score=proxy_score,
                summary=f"Genos local embedding analysis (pending full classification)",
                score_sources=["Genos-1.2B local inference"],
                evidence_refs=[],
            )
        )
    
    log_step(job_id, "gene_genos", "local_complete", {"variant_count": len(predictions)})
    
    return GeneAnalysisOutput(
        sample_id=sample_id,
        reference_genome=reference_genome,
        variants=predictions,
        generated_at=datetime.now(timezone.utc).isoformat(),
        model_stack=["Genos-1.2B-Local"],
        score_sources=["Genos-1.2B local inference"],
        mode="genos_local",
        tool_versions={"genos": "1.2B", "transformers": "4.52+"},
    )


def _parse_vcf(vcf_path: str) -> list[dict]:
    """Parse VCF file and extract variant information."""
    variants = []
    with open(vcf_path, "r") as f:
        for line in f:
            if line.startswith("#"):
                continue
            fields = line.strip().split("\t")
            if len(fields) < 5:
                continue
            variants.append({
                "chrom": fields[0],
                "pos": int(fields[1]),
                "ref": fields[3],
                "alt": fields[4].split(",")[0],  # Take first ALT allele
            })
    return variants


def _extract_sequence(variant: dict, reference_genome: str, window: int = 1024) -> str:
    """
    Extract genomic sequence around variant position.
    TODO: Implement using pyfaidx or similar library with reference FASTA.
    """
    # Placeholder - implement with actual reference genome access
    return "ATCG" * (window // 2)


def _classify_impact(score: float) -> str:
    """Classify variant impact level based on pathogenicity score."""
    if score >= 0.9:
        return "pathogenic"
    elif score >= 0.7:
        return "likely_pathogenic"
    elif score >= 0.3:
        return "uncertain"
    elif score >= 0.1:
        return "likely_benign"
    else:
        return "benign"
