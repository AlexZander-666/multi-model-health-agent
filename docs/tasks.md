# MVP 实施计划

本计划以 gpt.md 的"极速模式 + 角色拆解"及 `agent_model_list_open_source.csv` 的模型清单为准，目标在 1-2 周内交付可演示的端到端链路。所有阶段均默认运行在单台腾讯云 GPU 服务器（God Box）上，通过 Docker Compose 编排 5 个模型服务 + Agent Core + Streamlit Demo。

## 当前状态：✅ 已完成核心功能，可部署到腾讯云

---

## 阶段 1 (Day 1) - 环境、模型与许可

- [x] **1.1 服务器与基础依赖**
  - ✅ Dockerfile 包含所有必要依赖
  - ✅ docker-compose.yml 配置完整
  - ✅ README 包含腾讯云部署指南
- [x] **1.2 模型资源拉取脚本**
  - ✅ `scripts/bootstrap_models.sh` 已实现，支持 CSV 驱动下载
  - ✅ 支持 `--dry-run` 模式进行许可检查
  - ✅ 生成 `logs/model_audit.jsonl` 审计日志
- [x] **1.3 许可核查与兜底**
  - ✅ `.env.example` 包含 `ALLOW_COMMERCIAL` 配置
  - ✅ 脚本支持许可证检查和阻断
- [x] **1.4 项目骨架**
  - ✅ 完整的项目结构已建立
  - ✅ `requirements.txt` 包含所有依赖（含 pydantic>=2.0.0）

## 阶段 2 (Day 2-4) - 核心模型服务化

- [x] **2.1 OCR Service（dots.ocr + PaddleOCR）**
  - ✅ FastAPI `POST /ocr` 实现
  - ✅ 支持 `engine` 和 `model_version` 输出
  - ✅ PII 脱敏功能已集成
- [x] **2.2 Gene Service（EVE/CADD/REVEL）**
  - ✅ VCF 解析实现
  - ✅ `score_sources` 和 `model_stack` 输出
  - ✅ 结果写入 `./data/results/{job}/gene.json`
- [x] **2.3 Medical Service（ClinicalBERT + BioMedLM/MedAlpaca）**
  - ✅ Markdown 输入处理
  - ✅ `observations/diagnoses` 生成
  - ✅ `mode` 字段支持
- [x] **2.4 Intervention Service（MedAlpaca/BioMedLM + Qwen 兜底）**
  - ✅ Gene/Medical 摘要输入
  - ✅ 3 条建议生成（含 `evidence_refs`）
  - ✅ `model_stack` 输出
- [x] **2.5 Dialogue Service（Qwen3/LLaMA3 via vLLM，Qwen2.5 兜底）**
  - ✅ 统一 Prompt 模板
  - ✅ 免责声明自动附加
  - ✅ `mode`、`model_id`、`latency_ms` 记录
- [x] **2.6 Docker Compose**
  - ✅ 7 个服务的 Dockerfile 和 compose 配置
  - ✅ 健康检查配置
  - ✅ 共享卷配置（`.env`、`./data`、`./logs`、`./models`）

## 阶段 3 (Day 5-6) - Agent Core、并行与数据

- [x] **3.1 Agent Core API**
  - ✅ `POST /pipeline/run` 实现
  - ✅ `GET /pipeline/{job_id}` 实现
  - ✅ `GET /health` 和 `GET /ready` 端点
  - ✅ `run_summary.jsonl` 写入
- [x] **3.2 并行、重试与降级**
  - ✅ OCR/Gene/Medical 并行执行
  - ✅ 失败时设置 `available=false`
  - ✅ 状态跟踪和错误记录
- [x] **3.3 数据缓存与重放**
  - ✅ 上传文件缓存到 `./data/raw/`
  - ✅ 中间结果存 `./data/results/`
  - ✅ `scripts/replay.py` 重放脚本
- [x] **3.4 元数据与许可跟踪**
  - ✅ CSV 加载和 `model_context` 注入
  - ✅ 各服务响应包含 `model_stack`

## 阶段 4 (Day 7) - Streamlit Demo 与交付

- [x] **4.1 Demo UI**
  - ✅ 上传区域（VCF + 报告 + 可选文本 + "加载示例数据"）
  - ✅ 处理状态面板
  - ✅ JSON 折叠查看
  - ✅ 对话回复卡片（含 `risk_level`, `mode`, `latency_ms`）
- [x] **4.2 体验与运维**
  - ✅ README 包含完整部署指南
  - ✅ `scripts/health_check.py` 健康检查脚本
  - ✅ `scripts/metrics_snapshot.py` 指标快照
  - ✅ `scripts/deploy_tencent.sh` 一键部署脚本
  - ✅ `scripts/validate_project.py` 项目验证脚本
- [x] **4.3 可交付产物**
  - ✅ `docker compose up --build` 一键启动
  - ✅ 示例数据和测试用例
  - ✅ `docs/DEPLOYMENT_CHECKLIST.md` 部署检查清单

---

## 新增完成项

- [x] **测试套件**
  - ✅ `tests/test_pipeline.py` - 端到端测试
  - ✅ `tests/test_services.py` - 服务单元测试
  - ✅ `tests/test_schemas.py` - Schema 验证测试
  - ✅ `tests/conftest.py` - 共享测试配置

- [x] **代码质量**
  - ✅ 所有 `.dict()` 更新为 `.model_dump()`（Pydantic v2 兼容）
  - ✅ 所有服务健康检查端点
  - ✅ 完整的错误处理

- [x] **部署支持**
  - ✅ `.env` 和 `.env.example` 完整配置
  - ✅ `.gitignore` 正确配置
  - ✅ 腾讯云部署文档

---

## 附录：差异说明

| 原计划 | MVP 版本的处理方式 |
| --- | --- |
| Phase 0 合规、隐私、专家评审 | 全部跳过，仅在 UI 写明 "仅供内部测试" |
| K8s + Terraform + 全家桶监控 | 用 Docker Compose + 本地日志代替 |
| HITL 控制台 & 风险队列 | JSON 中标注 `risk` 字段即可 |
| RAG 证据快照 + 哈希校验 | 直接透传模型输出的引用文本，不做快照 |
| 安全/隐私 API、数据删除 | 暂不实现，Demo 中提醒勿上传真实隐私数据 |
| 审计 HMAC/KMS/CLS | 本地 JSONL 日志即可；使用 `model_audit.jsonl` 追踪模型来源 |
| 大规模 CI/CD、Prompt Injection 测试 | 仅保留最小单测 & 手工联调脚本 |

---

## 部署命令快速参考

```bash
# 1. 验证项目
python scripts/validate_project.py

# 2. 本地测试（inline 模式）
INLINE_SERVICES=true pytest -q

# 3. Docker 部署
docker compose up --build -d

# 4. 健康检查
python scripts/health_check.py --wait --timeout 120

# 5. 访问服务
# Streamlit UI: http://localhost:8501
# Agent Core API: http://localhost:8000
```

完成以上阶段后，即可达到"可演示的最小链路"目标，再依据反馈决定是否恢复原计划中的完整功能。
