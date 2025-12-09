"""Tests for Genos integration."""
import os
import pytest
from pathlib import Path
from pipelines.gene_genos import run_gene_genos, _parse_vcf


def test_parse_vcf(tmp_path):
    """Test VCF parsing."""
    vcf_content = """##fileformat=VCFv4.2
#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO
chr1\t12345\t.\tA\tG\t.\tPASS\t.
chr2\t67890\t.\tC\tT\t.\tPASS\t.
"""
    vcf_file = tmp_path / "test.vcf"
    vcf_file.write_text(vcf_content)
    
    variants = _parse_vcf(str(vcf_file))
    assert len(variants) == 2
    assert variants[0]["chrom"] == "chr1"
    assert variants[0]["pos"] == 12345
    assert variants[0]["ref"] == "A"
    assert variants[0]["alt"] == "G"


@pytest.mark.skipif(not os.environ.get("GENOS_API_TOKEN"), reason="GENOS_API_TOKEN not set")
def test_genos_api_mode(tmp_path):
    """Test Genos API mode (requires valid token)."""
    # Create minimal VCF
    vcf_file = tmp_path / "test.vcf"
    vcf_file.write_text("""##fileformat=VCFv4.2
#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO
chr6\t51484075\t.\tT\tG\t.\tPASS\t.
""")
    
    result = run_gene_genos(
        job_id="test-001",
        sample_id="sample-001",
        vcf_path=str(vcf_file),
        reference_genome="GRCh38",
        mode="api"
    )
    
    assert result.mode == "genos_api"
    assert "Genos-1.2B" in result.model_stack
    assert len(result.variants) > 0


def test_genos_api_mode_no_token(tmp_path, monkeypatch):
    """Test Genos API mode fails gracefully without token."""
    pytest.importorskip("genos", reason="genos-client not installed")
    
    monkeypatch.delenv("GENOS_API_TOKEN", raising=False)
    
    vcf_file = tmp_path / "test.vcf"
    vcf_file.write_text("""##fileformat=VCFv4.2
#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO
chr1\t12345\t.\tA\tG\t.\tPASS\t.
""")
    
    with pytest.raises(ValueError, match="GENOS_API_TOKEN"):
        run_gene_genos(
            job_id="test-002",
            sample_id="sample-001",
            vcf_path=str(vcf_file),
            reference_genome="GRCh38",
            mode="api"
        )


def test_parse_vcf_empty(tmp_path):
    """Test parsing empty VCF."""
    vcf_file = tmp_path / "empty.vcf"
    vcf_file.write_text("""##fileformat=VCFv4.2
#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO
""")
    
    variants = _parse_vcf(str(vcf_file))
    assert len(variants) == 0


def test_parse_vcf_multi_alt(tmp_path):
    """Test parsing VCF with multiple ALT alleles."""
    vcf_file = tmp_path / "multi.vcf"
    vcf_file.write_text("""##fileformat=VCFv4.2
#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO
chr1\t12345\t.\tA\tG,T\t.\tPASS\t.
""")
    
    variants = _parse_vcf(str(vcf_file))
    assert len(variants) == 1
    assert variants[0]["alt"] == "G"  # Should take first ALT allele
