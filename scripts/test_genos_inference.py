#!/usr/bin/env python3
"""
Genos-1.2B 推理测试脚本

用于验证 Genos 模型是否正确加载并能进行推理。
支持测试 embedding 提取和变异分析。

使用方法:
    python scripts/test_genos_inference.py
    python scripts/test_genos_inference.py --vcf demo/samples/sample_vcf_1.vcf
    python scripts/test_genos_inference.py --sequence ATCGATCG...
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent.resolve()
sys.path.insert(0, str(REPO_ROOT))


def test_model_loading(model_path: str):
    """测试模型加载"""
    print("\n" + "=" * 50)
    print("测试 1: 模型加载")
    print("=" * 50)
    
    import torch
    from transformers import AutoModel, AutoTokenizer
    
    print(f"模型路径: {model_path}")
    print(f"PyTorch 版本: {torch.__version__}")
    print(f"CUDA 可用: {torch.cuda.is_available()}")
    
    if torch.cuda.is_available():
        print(f"GPU: {torch.cuda.get_device_name(0)}")
        print(f"显存: {torch.cuda.get_device_properties(0).total_memory / 1e9:.1f} GB")
    
    start = time.time()
    
    print("\n加载 tokenizer...")
    tokenizer = AutoTokenizer.from_pretrained(model_path, trust_remote_code=True)
    
    print("加载模型...")
    model = AutoModel.from_pretrained(
        model_path,
        trust_remote_code=True,
        torch_dtype=torch.float16,
        device_map="auto",
    )
    
    load_time = time.time() - start
    device = str(next(model.parameters()).device)
    
    print(f"\n✅ 模型加载成功!")
    print(f"   设备: {device}")
    print(f"   数据类型: {model.dtype}")
    print(f"   加载时间: {load_time:.1f}s")
    
    return model, tokenizer


def test_embedding_extraction(model, tokenizer, sequence: str = None):
    """测试 embedding 提取"""
    print("\n" + "=" * 50)
    print("测试 2: Embedding 提取")
    print("=" * 50)
    
    import torch
    
    if sequence is None:
        # 生成测试序列
        sequence = "ATCGATCGATCGATCG" * 64  # 1024 bp
    
    print(f"序列长度: {len(sequence)} bp")
    print(f"序列预览: {sequence[:50]}...")
    
    start = time.time()
    
    inputs = tokenizer(sequence, return_tensors="pt", padding=True, truncation=True, max_length=2048)
    inputs = {k: v.to(model.device) for k, v in inputs.items()}
    
    with torch.no_grad():
        outputs = model(**inputs)
        embedding = outputs.last_hidden_state.mean(dim=1)
    
    inference_time = time.time() - start
    
    print(f"\n✅ Embedding 提取成功!")
    print(f"   Embedding 形状: {list(embedding.shape)}")
    print(f"   推理时间: {inference_time * 1000:.1f}ms")
    print(f"   Embedding 前5维: {embedding[0, :5].tolist()}")
    
    return embedding


def test_vcf_analysis(vcf_path: str):
    """测试 VCF 分析"""
    print("\n" + "=" * 50)
    print("测试 3: VCF 变异分析")
    print("=" * 50)
    
    # 设置环境变量
    os.environ["GENE_MODE"] = "genos"
    os.environ["GENOS_MODE"] = "local"
    
    from pipelines.gene_genos import run_gene_genos
    
    print(f"VCF 文件: {vcf_path}")
    
    start = time.time()
    
    result = run_gene_genos(
        job_id="test-inference",
        sample_id="test-sample",
        vcf_path=vcf_path,
        reference_genome="GRCh38",
        mode="local",
    )
    
    analysis_time = time.time() - start
    
    print(f"\n✅ VCF 分析成功!")
    print(f"   Job ID: {result.job_id}")
    print(f"   模式: {result.mode}")
    print(f"   模型栈: {result.model_stack}")
    print(f"   变异数量: {len(result.variants)}")
    print(f"   分析时间: {analysis_time:.1f}s")
    
    print("\n变异详情:")
    for i, var in enumerate(result.variants[:5]):  # 只显示前5个
        print(f"   {i+1}. {var}")
    
    if len(result.variants) > 5:
        print(f"   ... 还有 {len(result.variants) - 5} 个变异")
    
    return result


def test_batch_inference(model, tokenizer, batch_size: int = 4):
    """测试批量推理"""
    print("\n" + "=" * 50)
    print("测试 4: 批量推理")
    print("=" * 50)
    
    import torch
    
    # 生成批量测试序列
    sequences = [
        "ATCGATCGATCGATCG" * 64,  # 1024 bp
        "GCTAGCTAGCTAGCTA" * 64,
        "AAAAGGGGCCCCTTTT" * 64,
        "TATATATATATATATA" * 64,
    ][:batch_size]
    
    print(f"批次大小: {len(sequences)}")
    print(f"每条序列长度: {len(sequences[0])} bp")
    
    start = time.time()
    
    inputs = tokenizer(sequences, return_tensors="pt", padding=True, truncation=True, max_length=2048)
    inputs = {k: v.to(model.device) for k, v in inputs.items()}
    
    with torch.no_grad():
        outputs = model(**inputs)
        embeddings = outputs.last_hidden_state.mean(dim=1)
    
    batch_time = time.time() - start
    
    print(f"\n✅ 批量推理成功!")
    print(f"   Embeddings 形状: {list(embeddings.shape)}")
    print(f"   总时间: {batch_time * 1000:.1f}ms")
    print(f"   每条序列: {batch_time / len(sequences) * 1000:.1f}ms")
    
    return embeddings


def test_memory_usage():
    """测试显存使用"""
    print("\n" + "=" * 50)
    print("测试 5: 显存使用")
    print("=" * 50)
    
    import torch
    
    if not torch.cuda.is_available():
        print("⚠️ CUDA 不可用，跳过显存测试")
        return
    
    allocated = torch.cuda.memory_allocated() / 1e9
    reserved = torch.cuda.memory_reserved() / 1e9
    total = torch.cuda.get_device_properties(0).total_memory / 1e9
    
    print(f"已分配显存: {allocated:.2f} GB")
    print(f"已预留显存: {reserved:.2f} GB")
    print(f"总显存: {total:.2f} GB")
    print(f"使用率: {reserved / total * 100:.1f}%")


def main():
    parser = argparse.ArgumentParser(description="Genos-1.2B 推理测试")
    parser.add_argument("--model-path", default="models/Genos-1.2B", help="模型路径")
    parser.add_argument("--vcf", help="VCF 文件路径")
    parser.add_argument("--sequence", help="测试 DNA 序列")
    parser.add_argument("--batch-size", type=int, default=4, help="批量推理大小")
    parser.add_argument("--skip-vcf", action="store_true", help="跳过 VCF 测试")
    args = parser.parse_args()
    
    model_path = os.environ.get("GENOS_MODEL_PATH", args.model_path)
    os.environ["GENOS_MODEL_PATH"] = model_path
    
    print("=" * 50)
    print("Genos-1.2B 推理测试")
    print("=" * 50)
    
    try:
        # 测试 1: 模型加载
        model, tokenizer = test_model_loading(model_path)
        
        # 测试 2: Embedding 提取
        test_embedding_extraction(model, tokenizer, args.sequence)
        
        # 测试 3: VCF 分析
        if not args.skip_vcf:
            vcf_path = args.vcf
            if not vcf_path:
                # 使用默认测试 VCF
                vcf_path = REPO_ROOT / "demo" / "samples" / "sample_vcf_1.vcf"
                if not vcf_path.exists():
                    # 创建测试 VCF
                    vcf_path.parent.mkdir(parents=True, exist_ok=True)
                    vcf_path.write_text("""##fileformat=VCFv4.2
#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO
chr1\t12345\t.\tA\tG\t.\tPASS\t.
chr6\t51484075\t.\tT\tG\t.\tPASS\t.
""")
            test_vcf_analysis(str(vcf_path))
        
        # 测试 4: 批量推理
        test_batch_inference(model, tokenizer, args.batch_size)
        
        # 测试 5: 显存使用
        test_memory_usage()
        
        print("\n" + "=" * 50)
        print("🎉 所有测试通过!")
        print("=" * 50)
        
        return 0
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
