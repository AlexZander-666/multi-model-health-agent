# Multi-Model Health Agent (MVP)

This repository implements the MVP described in `docs/design.md`, `docs/requirements.md`, and `docs/tasks.md`. It delivers a fully local, Docker Compose–based stack that chains OCR → Gene → Medical → Intervention → Dialogue services behind a FastAPI Agent Core and a Streamlit demo. Every service logs structured JSONL events, references the `agent_model_list_open_source.csv` catalog, and produces JSON outputs containing `model_stack`, `score_sources`, and disclaimers mandated by the documents.

## Repository Layout

```
agent_core/            # FastAPI orchestrator (`/pipeline/run`, `/pipeline/{job_id}`)
services/              # Individual FastAPI services: ocr, gene, medical, intervention, dialogue
pipelines/             # Model-agnostic processing logic shared by services + Agent Core
streamlit_app/         # Demo UI with file upload, status board, JSON view
shared/                # Common utilities (PII sanitizer, schemas, logging helpers)
scripts/               # bootstrap_models.sh, metrics_snapshot.py, download helpers
data/raw|results/      # Uploaded inputs + JSON outputs per job
logs/                  # `*.jsonl` service logs + `run_summary.jsonl`, `model_audit.jsonl`
docs/                  # Design, requirements, implementation plan (authoritative spec)
demo/samples/          # Sample VCF + text report used by README and tests
```

See `docs/project_files.md` for a concise reference of every top-level directory plus contribution reminders.

## Quick Start

1. **Python environment (inline mode for tests/local debugging)**
   ```bash
   python -m venv .venv && source .venv/bin/activate
   pip install --upgrade pip && pip install -r requirements.txt
   cp .env.example .env  # adjust service URLs, model stacks, and license toggles
   INLINE_SERVICES=true uvicorn agent_core.app:app --reload
   ```
   In inline mode the Agent Core imports the same `pipelines/*.py` modules used by the microservices, which keeps unit tests fast yet guarantees identical behavior when you switch to Docker.

2. **Docker Compose (spec-compliant deployment)**
   ```bash
   docker compose up --build
   ```
   This starts seven containers: `agent_core`, `svc_ocr`, `svc_gene`, `svc_medical`, `svc_intervention`, `svc_dialogue`, and `streamlit`. Visit `http://localhost:8501` for the Streamlit UI. All services share `./data`, `./logs`, and `./models` via bind mounts as required by the MVP.

3. **Bootstrap models and data**
   ```bash
   chmod +x scripts/bootstrap_models.sh scripts/download_helpers.sh
   ./scripts/bootstrap_models.sh --dry-run   # license gating only
   ALLOW_COMMERCIAL=true ./scripts/bootstrap_models.sh
   ```
   The script walks through `agent_model_list_open_source.csv`, executes the CSV `download_command` for each entry, records `sha256`, and appends `logs/model_audit.jsonl` as described in the design doc. Non-commercial models block execution when `ALLOW_COMMERCIAL=false`.

## 腾讯云部署指南

### 快速部署

使用一键部署脚本：
```bash
chmod +x scripts/deploy_tencent.sh
./scripts/deploy_tencent.sh --dry-run  # 预览部署步骤
./scripts/deploy_tencent.sh            # 执行部署
```

### 手动部署步骤

1. **环境准备** (Day 0)
   ```bash
   # 更新系统
   sudo apt-get update && sudo apt-get upgrade -y
   
   # 安装 Docker
   curl -fsSL https://get.docker.com | sh
   sudo usermod -aG docker $USER
   
   # 安装 NVIDIA Container Toolkit (如有 GPU)
   distribution=$(. /etc/os-release;echo $ID$VERSION_ID)
   curl -s -L https://nvidia.github.io/nvidia-docker/gpgkey | sudo apt-key add -
   curl -s -L https://nvidia.github.io/nvidia-docker/$distribution/nvidia-docker.list | \
       sudo tee /etc/apt/sources.list.d/nvidia-docker.list
   sudo apt-get update && sudo apt-get install -y nvidia-container-toolkit
   sudo systemctl restart docker
   ```

2. **配置环境** (Day 1)
   ```bash
   cp .env.example .env
   # 编辑 .env 设置 HUGGINGFACE_TOKEN, PII_SALT 等
   
   # 引导模型下载
   chmod +x scripts/*.sh
   ./scripts/bootstrap_models.sh --dry-run
   ALLOW_COMMERCIAL=true ./scripts/bootstrap_models.sh
   ```

3. **启动服务** (Day 2)
   ```bash
   # 构建并启动
   docker compose up --build -d
   
   # 检查健康状态
   python scripts/health_check.py --wait --timeout 120
   
   # 运行测试
   INLINE_SERVICES=true pytest -q
   ```

4. **验证部署**
   - 访问 Streamlit UI: http://<服务器IP>:8501
   - 检查 Agent Core: http://<服务器IP>:8000/health
   - 查看日志: `tail -f logs/*.jsonl`

### 服务端口

| 服务 | 端口 | 说明 |
|------|------|------|
| Agent Core | 8000 | 主 API 入口 |
| OCR Service | 8081 | 文档解析 |
| Gene Service | 8082 | 基因分析 |
| Medical Service | 8083 | 医疗分析 |
| Intervention Service | 8084 | 干预建议 |
| Dialogue Service | 8085 | 对话生成 |
| Streamlit | 8501 | Web UI |

### 常用命令

```bash
# 查看服务状态
docker compose ps

# 查看日志
docker compose logs -f [service_name]

# 重启服务
docker compose restart [service_name]

# 停止所有服务
docker compose down

# 清理并重建
docker compose down -v && docker compose up --build -d
```

## Genos-1.2B 基因组基础模型集成

本项目已集成 BGI 华大智造的 Genos-1.2B 基因组基础模型，提供更强大的变异致病性预测能力。

### 快速启用

```bash
# 方式 1: 使用云端 API（推荐，无需下载模型）
echo "GENE_MODE=genos" >> .env
echo "GENOS_MODE=api" >> .env
echo "GENOS_API_TOKEN=your_token_here" >> .env  # 从 https://cloud.stomics.tech 获取

# 方式 2: 本地部署（需要 ~5GB 模型 + 4-6GB GPU 显存）
echo "GENE_MODE=genos" >> .env
echo "GENOS_MODE=local" >> .env
./scripts/bootstrap_models.sh  # 自动下载 Genos-1.2B
```

### 核心优势

- **更高准确率**：91%+ vs 传统方案 85%
- **长序列支持**：8K-1M 碱基对上下文
- **端到端推理**：单一模型替代多工具拼接
- **MIT 许可证**：允许商业使用

详细文档请参考 [docs/GENOS_INTEGRATION.md](docs/GENOS_INTEGRATION.md)

## Configuration Notes

- `.env` exposes `SERVICE_TIMEOUT_SECONDS` so that Tencent Cloud deployments can widen HTTPX timeouts when GPU inference exceeds the local 60s default.
- `/pipeline/run` accepts multiple `report_files`. Agent Core OCRs every uploaded report, merges the Markdown for the Medical step, and records per-file stats so Streamlit can display them.
- **Genos Integration**: Set `GENE_MODE=genos` to enable Genos-1.2B for variant analysis. Choose `GENOS_MODE=api` (cloud) or `local` (self-hosted).

## Pipeline Behavior

1. `POST /pipeline/run` (Agent Core) accepts a VCF file, optional report files, optional notes, and a user query. Files are saved under `data/raw/{job_id}`.
2. OCR, Gene, and Medical steps run in parallel. OCR is optional (skipped when no report is attached) and applies the shared PII sanitizer to protect logs.
3. Gene Service parses VCF, injects `score_sources` (`CADD v1.7`, `REVEL v1.3`, `EVEscape`) and `tool_versions`, and emits `GeneAnalysisOutput` JSON compatible with section 4.1 of the requirements.
4. Medical Service ingests OCR Markdown or user notes, runs deterministic heuristics that emulate `ClinicalBERT + BioMedLM`, and produces `observations`, `diagnoses`, `mode`, and `model_stack`.
5. Intervention Service merges gene + medical summaries, synthesizes at least three recommendations, and preserves `evidence_refs` plus a placeholder `retrieval_refs` array.
6. Dialogue Service consumes all upstream JSON, references `score_sources` in the prompt, and appends “以上内容仅供测试，不构成医疗建议” to every reply. Timeout and fallback fields are logged for downstream analysis.
7. Agent Core writes `data/results/{job_id}/pipeline_state.json`, emits `logs/run_summary.jsonl`, and exposes `GET /pipeline/{job_id}` for Streamlit and CLI clients. Each service also writes `logs/<service>.jsonl` lines that include `job_id`, `model_stack`, `mode`, and timing metadata mandated by the MVP documentation.

## Running Tests

```bash
pytest -q
```

The suite exercises the inline pipeline against `demo/samples/sample_vcf_1.vcf` and ensures every stage returns structurally correct JSON with the correct disclaimers and source metadata.

## Monitoring & Diagnostics

- Tail service logs: `tail -f logs/*.jsonl`
- Compute a quick failure/throughput snapshot: `python scripts/metrics_snapshot.py`
- Inspect the latest audit entries: `tail logs/model_audit.jsonl`
- Replay a cached job via Agent Core: `python scripts/replay.py <job_id>`

## Streamlit Demo

The Streamlit UI (http://localhost:8501) exposes:

- Upload panel for VCF + optional report files + manual notes, with “use sample data” shortcut
- Status board mirroring `OCR/Gene/Medical/Intervention/Dialogue` state transitions
- Collapsible JSON viewers for each stage (`score_sources`, `model_stack`, `mode`)
- Dialogue card that displays the reply, risk level, model path, and disclaimer

All visible data comes from `GET /pipeline/{job_id}` so UI state always matches backend state even after refreshes.

## Compliance Checklist

- `scripts/bootstrap_models.sh` implements CSV-driven downloads, SHA256 recording, `hf-mirror` fallbacks, and license gating.
- `.env.example` documents every service URL, model stack, and override flag referenced in `design.md` and `requirements.md`.
- Every API reply includes `model_stack`, `score_sources`, timestamps, and `mode` fields, matching the MVP schema tables.
- Logs stay local (JSONL) with no external sinks, meeting the “text logs only” requirement.
- Dialogue replies always end with the mandatory disclaimer; Streamlit also shows it in the header.

Refer to `docs/tasks.md` to cross-check the work breakdown—each phase now maps to actual code, configuration, or documentation in this repository.
