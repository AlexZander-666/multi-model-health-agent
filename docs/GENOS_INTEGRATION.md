# Genos-1.2B 集成文档

## 概述

Genos-1.2B 是 BGI 华大智造开发的人类基因组基础模型，已集成到 Gene Service 中，提供变异致病性预测和 DNA embedding 提取能力。

## 核心能力

- **变异致病性预测**：评估基因变异是否致病（Pathogenic/Benign）
- **DNA Embedding 提取**：从 DNA 序列生成深度学习向量表示
- **长序列建模**：支持 8K-128K 碱基对的上下文（最高 1M）
- **单碱基分辨率**：精确到单个碱基的分析能力

## 模型规格

| 参数 | Genos-1.2B |
|------|-----------|
| 总参数量 | 1.2B |
| 激活参数 | 0.33B |
| 架构 | MoE (Mixture of Experts) |
| 专家数量 | 8 |
| 上下文长度 | 最高 1M bp |
| 许可证 | MIT License |

## 使用模式

### 1. API 模式（推荐）

通过 DCS Cloud 调用 Genos 云端 API，无需本地部署模型。

**配置**：
```bash
# .env
GENE_MODE=genos
GENOS_MODE=api
GENOS_API_TOKEN=your_token_here  # 从 https://cloud.stomics.tech 获取
```

**优点**：
- 无需下载 ~5GB 模型文件
- 无 GPU 显存占用
- 自动更新到最新模型版本
- 更快的推理速度（云端优化）

**获取 API Token**：
1. 访问 [DCS Cloud](https://cloud.stomics.tech/#/login)
2. 登录后进入 **个人中心 → API Key 管理**
3. 点击 **"创建 API Key"**
4. 复制并保存 Token

### 2. 本地模式

在本地服务器上部署 Genos-1.2B 模型。

**配置**：
```bash
# .env
GENE_MODE=genos
GENOS_MODE=local
GENOS_MODEL_PATH=models/Genos-1.2B
```

**下载模型**：
```bash
# 设置环境变量
export GENOS_MODE=local

# 运行 bootstrap 脚本
./scripts/bootstrap_models.sh
```

**资源需求**：
- GPU 显存：~4-6GB
- 磁盘空间：~5GB
- 依赖：torch, transformers, pyfaidx

## 集成架构

```
VCF 文件输入
    ↓
Gene Service (services/gene.py)
    ↓
根据 GENE_MODE 路由
    ↓
┌─────────────────┬─────────────────────────┐
│ mode=genos      │ mode=default            │
│                 │                         │
│ gene_genos.py   │ gene.py (原有逻辑)      │
│ ├─ API 模式     │ ├─ EVE/EVEscape         │
│ │  └─ genos-    │ ├─ CADD v1.7            │
│ │     client    │ ├─ REVEL v1.3           │
│ └─ Local 模式   │ └─ BioMedLM 解释        │
│    └─ Genos-    │                         │
│       1.2B      │                         │
└─────────────────┴─────────────────────────┘
    ↓
GeneAnalysisOutput (shared/schemas.py)
```

## API 响应格式

```json
{
  "job_id": "abc-123",
  "sample_id": "sample-001",
  "variants": [
    {
      "variant": "chr6:51484075:T>G",
      "prediction": "Pathogenic",
      "score_pathogenic": 0.87,
      "score_benign": 0.13
    }
  ],
  "model_stack": ["Genos-1.2B-API"],
  "score_sources": ["Genos-1.2B via DCS Cloud"],
  "mode": "genos_api",
  "tool_versions": {
    "genos_client": "latest"
  }
}
```

## 测试

```bash
# 运行 Genos 集成测试
pytest tests/test_gene_genos.py -v

# 测试 VCF 解析
pytest tests/test_gene_genos.py::test_parse_vcf -v

# 测试 API 模式（需要 token）
export GENOS_API_TOKEN=your_token
pytest tests/test_gene_genos.py::test_genos_api_mode -v
```

## 性能对比

| 指标 | 传统方案 (EVE+CADD+REVEL) | Genos-1.2B |
|------|--------------------------|-----------|
| 准确率 | ~85% | ~91%+ |
| 长序列支持 | 有限 | 8K-1M bp |
| 推理速度 | 慢（多工具拼接） | 快（端到端） |
| 部署复杂度 | 高（多个大文件） | 低（单一模型/API） |
| 可解释性 | 需额外 LLM | 内置 embedding |

## 故障排查

### API 模式

**问题**：`GENOS_API_TOKEN environment variable not set`
- **解决**：在 `.env` 中设置 `GENOS_API_TOKEN`

**问题**：`genos-client not installed`
- **解决**：`pip install genos-client`

**问题**：API 返回 401 错误
- **解决**：检查 token 是否有效，访问 DCS Cloud 重新生成

### 本地模式

**问题**：`transformers and torch required for local mode`
- **解决**：`pip install torch transformers pyfaidx`

**问题**：模型加载失败
- **解决**：检查 `GENOS_MODEL_PATH` 是否正确，重新运行 bootstrap 脚本

**问题**：GPU 显存不足
- **解决**：切换到 API 模式，或使用更小的批次大小

## 环境变量参考

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `GENE_MODE` | `default` | 基因分析模式：`default`, `genos`, `mvp_legacy` |
| `GENOS_MODE` | `api` | Genos 运行模式：`api` (云端), `local` (本地) |
| `GENOS_API_TOKEN` | - | DCS Cloud API Token（API 模式必需） |
| `GENOS_MODEL_PATH` | `models/Genos-1.2B` | 本地模型路径（本地模式必需） |
| `REFERENCE_GENOME` | `GRCh38` | 参考基因组版本：`GRCh37`, `GRCh38` |

## 相关资源

- **Genos 官方仓库**：https://github.com/BGI-HangzhouAI/Genos
- **Hugging Face 模型**：https://huggingface.co/BGI-HangzhouAI/Genos-1.2B
- **SDK 文档**：https://genos-client.readthedocs.io
- **DCS Cloud 平台**：https://cloud.stomics.tech
- **论文**：[Genos: A Human-Centric Genomic Foundation Model](https://doi.org/10.1093/gigascience/giaf132)

## 许可证

Genos-1.2B 采用 MIT License，允许商业和非商业使用。

## 更新日志

- **2025-12-05**：初始集成，支持 API 和本地模式
- 支持变异致病性预测
- 支持 VCF 文件解析
- 添加完整测试套件
