#!/usr/bin/env python3
"""Validate project structure and configuration before deployment."""

from __future__ import annotations

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def check_file_exists(path: Path, description: str) -> bool:
    """Check if a file exists."""
    exists = path.exists()
    status = "✅" if exists else "❌"
    print(f"  {status} {description}: {path.relative_to(REPO_ROOT)}")
    return exists


def check_dir_exists(path: Path, description: str) -> bool:
    """Check if a directory exists."""
    exists = path.is_dir()
    status = "✅" if exists else "❌"
    print(f"  {status} {description}: {path.relative_to(REPO_ROOT)}")
    return exists


def check_env_var(name: str, required: bool = True) -> bool:
    """Check if an environment variable is set."""
    value = os.environ.get(name)
    if value:
        # Mask sensitive values
        if "TOKEN" in name or "SALT" in name or "KEY" in name:
            display = f"{value[:4]}..." if len(value) > 4 else "***"
        else:
            display = value[:50] + "..." if len(value) > 50 else value
        print(f"  ✅ {name}={display}")
        return True
    elif required:
        print(f"  ❌ {name} (not set)")
        return False
    else:
        print(f"  ⚠️  {name} (optional, not set)")
        return True


def validate_structure() -> bool:
    """Validate project directory structure."""
    print("\n📁 Checking project structure...")
    
    checks = [
        check_dir_exists(REPO_ROOT / "agent_core", "Agent Core module"),
        check_dir_exists(REPO_ROOT / "services", "Services module"),
        check_dir_exists(REPO_ROOT / "pipelines", "Pipelines module"),
        check_dir_exists(REPO_ROOT / "shared", "Shared module"),
        check_dir_exists(REPO_ROOT / "streamlit_app", "Streamlit app"),
        check_dir_exists(REPO_ROOT / "scripts", "Scripts"),
        check_dir_exists(REPO_ROOT / "tests", "Tests"),
        check_dir_exists(REPO_ROOT / "data" / "raw", "Data raw directory"),
        check_dir_exists(REPO_ROOT / "data" / "results", "Data results directory"),
        check_dir_exists(REPO_ROOT / "logs", "Logs directory"),
        check_dir_exists(REPO_ROOT / "models", "Models directory"),
        check_dir_exists(REPO_ROOT / "demo" / "samples", "Demo samples"),
    ]
    
    return all(checks)


def validate_files() -> bool:
    """Validate required files exist."""
    print("\n📄 Checking required files...")
    
    checks = [
        check_file_exists(REPO_ROOT / "requirements.txt", "Requirements"),
        check_file_exists(REPO_ROOT / "Dockerfile", "Dockerfile"),
        check_file_exists(REPO_ROOT / "docker-compose.yml", "Docker Compose"),
        check_file_exists(REPO_ROOT / ".env.example", "Environment example"),
        check_file_exists(REPO_ROOT / ".env", "Environment file"),
        check_file_exists(REPO_ROOT / "README.md", "README"),
        check_file_exists(REPO_ROOT / "agent_model_list_open_source.csv", "Model list"),
        check_file_exists(REPO_ROOT / "scripts" / "bootstrap_models.sh", "Bootstrap script"),
        check_file_exists(REPO_ROOT / "scripts" / "deploy_tencent.sh", "Deploy script"),
        check_file_exists(REPO_ROOT / "scripts" / "health_check.py", "Health check"),
        check_file_exists(REPO_ROOT / "demo" / "samples" / "sample_vcf_1.vcf", "Sample VCF"),
        check_file_exists(REPO_ROOT / "demo" / "samples" / "sample_report_1.txt", "Sample report 1"),
        check_file_exists(REPO_ROOT / "demo" / "samples" / "sample_report_2.txt", "Sample report 2"),
    ]
    
    return all(checks)


def validate_python_imports() -> bool:
    """Validate Python imports work correctly."""
    print("\n🐍 Checking Python imports...")
    
    try:
        sys.path.insert(0, str(REPO_ROOT))
        
        # Core imports
        from shared.schemas import (
            GeneAnalysisOutput,
            MedicalAnalysisOutput,
            InterventionOutput,
            DialogueResponse,
            OCRResponse,
        )
        print("  ✅ shared.schemas")
        
        from shared.utils import now_iso, DATA_RAW_DIR, DATA_RESULTS_DIR
        print("  ✅ shared.utils")
        
        from shared.logs import log_service_event
        print("  ✅ shared.logs")
        
        from shared.pii import sanitize_text
        print("  ✅ shared.pii")
        
        from pipelines.ocr import run_ocr
        print("  ✅ pipelines.ocr")
        
        from pipelines.gene import run_gene
        print("  ✅ pipelines.gene")
        
        from pipelines.medical import run_medical
        print("  ✅ pipelines.medical")
        
        from pipelines.intervention import run_intervention
        print("  ✅ pipelines.intervention")
        
        from pipelines.dialogue import run_dialogue
        print("  ✅ pipelines.dialogue")
        
        from agent_core.app import app
        print("  ✅ agent_core.app")
        
        return True
        
    except ImportError as e:
        print(f"  ❌ Import error: {e}")
        return False
    except Exception as e:
        print(f"  ❌ Unexpected error: {e}")
        return False


def validate_env_config() -> bool:
    """Validate environment configuration."""
    print("\n⚙️  Checking environment configuration...")
    
    # Load .env if exists
    env_file = REPO_ROOT / ".env"
    if env_file.exists():
        with open(env_file) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    os.environ.setdefault(key.strip(), value.strip())
    
    required = [
        check_env_var("INLINE_SERVICES", required=False),
        check_env_var("REFERENCE_GENOME", required=False),
        check_env_var("DIALOGUE_MODEL_ID", required=False),
    ]
    
    optional = [
        check_env_var("HUGGINGFACE_TOKEN", required=False),
        check_env_var("PII_SALT", required=False),
        check_env_var("ALLOW_COMMERCIAL", required=False),
    ]
    
    return all(required)


def main():
    print("=" * 60)
    print("Multi-Model Health Agent - Project Validation")
    print("=" * 60)
    
    results = []
    
    results.append(("Structure", validate_structure()))
    results.append(("Files", validate_files()))
    results.append(("Python Imports", validate_python_imports()))
    results.append(("Environment", validate_env_config()))
    
    print("\n" + "=" * 60)
    print("Summary")
    print("=" * 60)
    
    all_passed = True
    for name, passed in results:
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"  {status}: {name}")
        if not passed:
            all_passed = False
    
    print("=" * 60)
    
    if all_passed:
        print("🎉 All validations passed! Ready for deployment.")
        return 0
    else:
        print("⚠️  Some validations failed. Please fix issues before deployment.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
