#!/usr/bin/env python3
"""
Genos-1.2B 本地部署与测试一键脚本

功能：
1. 检查系统环境（GPU、CUDA、磁盘空间）
2. 安装必要依赖
3. 下载 Genos-1.2B 模型
4. 验证模型加载
5. 运行集成测试
6. 启动服务测试

使用方法：
    python scripts/deploy_genos_local.py [--skip-download] [--skip-test] [--dry-run]
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path


# 配置
REPO_ROOT = Path(__file__).parent.parent.resolve()
MODEL_PATH = REPO_ROOT / "models" / "Genos-1.2B"
LOG_FILE = REPO_ROOT / "logs" / "genos_deploy.jsonl"
ENV_FILE = REPO_ROOT / ".env"
HF_REPO = "BGI-HangzhouAI/Genos-1.2B"
HF_MIRROR = "https://hf-mirror.com/BGI-HangzhouAI/Genos-1.2B"

# 最低要求
MIN_GPU_MEMORY_GB = 6
MIN_DISK_SPACE_GB = 10
MIN_PYTHON_VERSION = (3, 10)


def log_event(event: str, status: str, details: dict = None):
    """记录部署事件到 JSONL 日志"""
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "ts": datetime.now().isoformat(),
        "event": event,
        "status": status,
        "details": details or {},
    }
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    
    # 同时打印到控制台
    icon = "✅" if status == "success" else "❌" if status == "error" else "⏳"
    print(f"{icon} [{event}] {status}")
    if details:
        for k, v in details.items():
            print(f"   {k}: {v}")


def run_command(cmd: list, check: bool = True, capture: bool = False) -> subprocess.CompletedProcess:
    """运行命令并返回结果"""
    print(f"   > {' '.join(cmd)}")
    return subprocess.run(
        cmd,
        check=check,
        capture_output=capture,
        text=True,
        cwd=str(REPO_ROOT),
    )


def check_python_version() -> bool:
    """检查 Python 版本"""
    version = sys.version_info[:2]
    ok = version >= MIN_PYTHON_VERSION
    log_event("check_python", "success" if ok else "error", {
        "current": f"{version[0]}.{version[1]}",
        "required": f"{MIN_PYTHON_VERSION[0]}.{MIN_PYTHON_VERSION[1]}+",
    })
    return ok


def check_gpu() -> dict:
    """检查 GPU 环境"""
    gpu_info = {"available": False, "name": None, "memory_gb": 0, "cuda_version": None}
    
    try:
        import torch
        if hasattr(torch, 'cuda') and torch.cuda.is_available():
            gpu_info["available"] = True
            gpu_info["name"] = torch.cuda.get_device_name(0)
            gpu_info["memory_gb"] = round(torch.cuda.get_device_properties(0).total_memory / 1e9, 1)
            gpu_info["cuda_version"] = torch.version.cuda
    except (ImportError, Exception):
        pass
    
    # 也尝试用 nvidia-smi
    if not gpu_info["available"]:
        try:
            result = run_command(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"], 
                               check=False, capture=True)
            if result.returncode == 0:
                parts = result.stdout.strip().split(", ")
                gpu_info["available"] = True
                gpu_info["name"] = parts[0]
                if len(parts) > 1:
                    mem_str = parts[1].replace(" MiB", "")
                    gpu_info["memory_gb"] = round(int(mem_str) / 1024, 1)
        except FileNotFoundError:
            pass
    
    status = "success" if gpu_info["available"] and gpu_info["memory_gb"] >= MIN_GPU_MEMORY_GB else "warning"
    log_event("check_gpu", status, gpu_info)
    return gpu_info


def check_disk_space() -> dict:
    """检查磁盘空间"""
    total, used, free = shutil.disk_usage(REPO_ROOT)
    free_gb = round(free / 1e9, 1)
    ok = free_gb >= MIN_DISK_SPACE_GB
    
    info = {
        "free_gb": free_gb,
        "required_gb": MIN_DISK_SPACE_GB,
        "path": str(REPO_ROOT),
    }
    log_event("check_disk", "success" if ok else "error", info)
    return info


def install_dependencies() -> bool:
    """安装必要依赖"""
    log_event("install_deps", "running")
    
    deps = [
        "torch>=2.0.0",
        "transformers>=4.52.0",
        "accelerate",
        "safetensors",
        "pyfaidx",
    ]
    
    try:
        # 使用 pip show 检查是否已安装（比 __import__ 更可靠）
        missing = []
        for dep in deps:
            pkg_name = dep.split(">=")[0].split("==")[0]
            result = subprocess.run(
                [sys.executable, "-m", "pip", "show", pkg_name],
                capture_output=True,
                text=True,
            )
            if result.returncode != 0:
                missing.append(dep)
        
        if missing:
            print(f"   安装缺失依赖: {missing}")
            run_command([sys.executable, "-m", "pip", "install"] + missing)
            
            # 如果安装了 torch 或 transformers，提示需要重启
            critical_deps = {"torch", "transformers"}
            installed_critical = [d.split(">=")[0] for d in missing if d.split(">=")[0] in critical_deps]
            if installed_critical:
                print(f"\n   ⚠️ 已安装关键依赖: {installed_critical}")
                print("   请重新运行此脚本以使新安装的包生效:")
                print(f"   python {sys.argv[0]} --skip-download")
                log_event("install_deps", "restart_required", {"installed": missing})
                return True  # 返回成功但后续验证会失败，提示用户重启
        else:
            print("   所有依赖已安装")
        
        log_event("install_deps", "success", {"installed": missing or "all present"})
        return True
    except Exception as e:
        log_event("install_deps", "error", {"error": str(e)})
        return False


def download_model(use_mirror: bool = False, force: bool = False) -> bool:
    """下载 Genos-1.2B 模型"""
    if MODEL_PATH.exists() and not force:
        # 检查是否完整
        config_file = MODEL_PATH / "config.json"
        if config_file.exists():
            log_event("download_model", "skipped", {"reason": "already exists", "path": str(MODEL_PATH)})
            return True
    
    log_event("download_model", "running", {"target": str(MODEL_PATH)})
    MODEL_PATH.mkdir(parents=True, exist_ok=True)
    
    try:
        # 方式 1: 使用 huggingface_hub
        try:
            from huggingface_hub import snapshot_download
            print("   使用 huggingface_hub 下载...")
            snapshot_download(
                repo_id=HF_REPO,
                local_dir=str(MODEL_PATH),
                resume_download=True,
                local_dir_use_symlinks=False,
            )
            log_event("download_model", "success", {"method": "huggingface_hub"})
            return True
        except Exception as e:
            print(f"   huggingface_hub 下载失败: {e}")
        
        # 方式 2: 使用 git clone
        print("   尝试使用 git clone...")
        repo_url = HF_MIRROR if use_mirror else f"https://huggingface.co/{HF_REPO}"
        
        # 先安装 git-lfs
        run_command(["git", "lfs", "install"], check=False)
        
        if MODEL_PATH.exists():
            shutil.rmtree(MODEL_PATH)
        
        run_command(["git", "clone", "--depth=1", repo_url, str(MODEL_PATH)])
        log_event("download_model", "success", {"method": "git clone", "url": repo_url})
        return True
        
    except Exception as e:
        log_event("download_model", "error", {"error": str(e)})
        return False


def verify_model() -> bool:
    """验证模型加载"""
    log_event("verify_model", "running")
    
    try:
        import torch
        from transformers import AutoModel, AutoTokenizer
        
        print("   加载 tokenizer...")
        tokenizer = AutoTokenizer.from_pretrained(str(MODEL_PATH), trust_remote_code=True)
        
        print("   加载模型...")
        model = AutoModel.from_pretrained(
            str(MODEL_PATH),
            trust_remote_code=True,
            torch_dtype=torch.float16,
            device_map="auto",
        )
        
        device = str(next(model.parameters()).device)
        print(f"   模型加载到: {device}")
        
        # 测试推理
        print("   测试推理...")
        test_seq = "ATCGATCGATCGATCG" * 64  # 1024 bp
        inputs = tokenizer(test_seq, return_tensors="pt", padding=True, truncation=True, max_length=2048)
        inputs = {k: v.to(model.device) for k, v in inputs.items()}
        
        with torch.no_grad():
            outputs = model(**inputs)
            embedding = outputs.last_hidden_state.mean(dim=1)
        
        log_event("verify_model", "success", {
            "device": device,
            "embedding_shape": list(embedding.shape),
            "dtype": str(model.dtype),
        })
        
        # 清理显存
        del model, tokenizer
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        
        return True
        
    except Exception as e:
        log_event("verify_model", "error", {"error": str(e)})
        import traceback
        traceback.print_exc()
        return False


def update_env_file():
    """更新 .env 文件"""
    log_event("update_env", "running")
    
    env_vars = {
        "GENE_MODE": "genos",
        "GENOS_MODE": "local",
        "GENOS_MODEL_PATH": str(MODEL_PATH),
    }
    
    # 读取现有 .env
    existing = {}
    if ENV_FILE.exists():
        with open(ENV_FILE, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    existing[key] = value
    
    # 更新
    existing.update(env_vars)
    
    # 写回
    with open(ENV_FILE, "w", encoding="utf-8") as f:
        for key, value in existing.items():
            f.write(f"{key}={value}\n")
    
    log_event("update_env", "success", env_vars)


def run_tests() -> bool:
    """运行集成测试"""
    log_event("run_tests", "running")
    
    # 设置环境变量
    env = os.environ.copy()
    env["GENE_MODE"] = "genos"
    env["GENOS_MODE"] = "local"
    env["GENOS_MODEL_PATH"] = str(MODEL_PATH)
    
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "tests/test_gene_genos.py", "-v"],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
        )
        
        success = result.returncode == 0
        log_event("run_tests", "success" if success else "error", {
            "returncode": result.returncode,
            "stdout_tail": result.stdout[-500:] if result.stdout else "",
            "stderr_tail": result.stderr[-500:] if result.stderr else "",
        })
        
        print(result.stdout)
        if result.stderr:
            print(result.stderr)
        
        return success
        
    except Exception as e:
        log_event("run_tests", "error", {"error": str(e)})
        return False


def run_integration_test() -> bool:
    """运行端到端集成测试"""
    log_event("integration_test", "running")
    
    try:
        # 设置环境变量
        os.environ["GENE_MODE"] = "genos"
        os.environ["GENOS_MODE"] = "local"
        os.environ["GENOS_MODEL_PATH"] = str(MODEL_PATH)
        os.environ["INLINE_SERVICES"] = "true"
        
        # 确保项目根目录在 sys.path 中
        if str(REPO_ROOT) not in sys.path:
            sys.path.insert(0, str(REPO_ROOT))
        
        # 导入并测试
        from pipelines.gene_genos import run_gene_genos
        
        # 使用示例 VCF
        sample_vcf = REPO_ROOT / "demo" / "samples" / "sample_vcf_1.vcf"
        if not sample_vcf.exists():
            # 创建测试 VCF
            sample_vcf.parent.mkdir(parents=True, exist_ok=True)
            sample_vcf.write_text("""##fileformat=VCFv4.2
#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO
chr1\t12345\t.\tA\tG\t.\tPASS\t.
chr6\t51484075\t.\tT\tG\t.\tPASS\t.
""")
        
        print("   运行 Genos 本地推理...")
        result = run_gene_genos(
            job_id="genos-deploy-test",
            sample_id="test-sample",
            vcf_path=str(sample_vcf),
            reference_genome="GRCh38",
            mode="local",
        )
        
        log_event("integration_test", "success", {
            "job_id": "genos-deploy-test",
            "mode": result.mode,
            "model_stack": result.model_stack,
            "variant_count": len(result.variants),
        })
        
        print(f"   结果: {result.model_dump_json(indent=2)}")
        return True
        
    except Exception as e:
        log_event("integration_test", "error", {"error": str(e)})
        import traceback
        traceback.print_exc()
        return False


def print_summary(results: dict):
    """打印部署总结"""
    print("\n" + "=" * 60)
    print("Genos-1.2B 本地部署总结")
    print("=" * 60)
    
    all_success = all(results.values())
    
    for step, success in results.items():
        icon = "✅" if success else "❌"
        print(f"  {icon} {step}")
    
    print("=" * 60)
    
    if all_success:
        print("🎉 部署成功！")
        print("\n使用方法:")
        print("  1. 启动服务:")
        print("     set INLINE_SERVICES=true")
        print("     uvicorn agent_core.app:app --reload")
        print("\n  2. 或使用 Docker Compose:")
        print("     docker compose up --build")
        print("\n  3. 访问 Streamlit UI:")
        print("     http://localhost:8501")
    else:
        print("⚠️ 部署未完全成功，请检查上述错误")
    
    print(f"\n日志文件: {LOG_FILE}")


def main():
    parser = argparse.ArgumentParser(description="Genos-1.2B 本地部署脚本")
    parser.add_argument("--skip-download", action="store_true", help="跳过模型下载")
    parser.add_argument("--skip-test", action="store_true", help="跳过测试")
    parser.add_argument("--use-mirror", action="store_true", help="使用国内镜像下载")
    parser.add_argument("--force-download", action="store_true", help="强制重新下载模型")
    parser.add_argument("--dry-run", action="store_true", help="仅检查环境，不执行部署")
    args = parser.parse_args()
    
    print("=" * 60)
    print("Genos-1.2B 本地部署脚本")
    print("=" * 60)
    print(f"项目根目录: {REPO_ROOT}")
    print(f"模型路径: {MODEL_PATH}")
    print()
    
    results = {}
    
    # Step 1: 检查 Python 版本
    results["check_python"] = check_python_version()
    if not results["check_python"]:
        print("❌ Python 版本不满足要求")
        return 1
    
    # Step 2: 检查 GPU
    gpu_info = check_gpu()
    results["check_gpu"] = gpu_info["available"]
    if not gpu_info["available"]:
        print("⚠️ 未检测到 GPU，将使用 CPU 模式（速度较慢）")
    
    # Step 3: 检查磁盘空间
    disk_info = check_disk_space()
    results["check_disk"] = disk_info["free_gb"] >= MIN_DISK_SPACE_GB
    if not results["check_disk"]:
        print(f"❌ 磁盘空间不足: {disk_info['free_gb']}GB < {MIN_DISK_SPACE_GB}GB")
        return 1
    
    if args.dry_run:
        print("\n[dry-run] 环境检查完成，跳过实际部署")
        print_summary(results)
        return 0
    
    # Step 4: 安装依赖
    results["install_deps"] = install_dependencies()
    if not results["install_deps"]:
        print("❌ 依赖安装失败")
        return 1
    
    # Step 5: 下载模型
    if not args.skip_download:
        results["download_model"] = download_model(
            use_mirror=args.use_mirror,
            force=args.force_download,
        )
        if not results["download_model"]:
            print("❌ 模型下载失败")
            return 1
    else:
        results["download_model"] = MODEL_PATH.exists()
    
    # Step 6: 验证模型
    results["verify_model"] = verify_model()
    if not results["verify_model"]:
        print("❌ 模型验证失败")
        return 1
    
    # Step 7: 更新环境变量
    update_env_file()
    results["update_env"] = True
    
    # Step 8: 运行测试
    if not args.skip_test:
        results["run_tests"] = run_tests()
        results["integration_test"] = run_integration_test()
    
    # 打印总结
    print_summary(results)
    
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
