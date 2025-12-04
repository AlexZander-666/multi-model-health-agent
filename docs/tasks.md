# MVP 实施计划

本计划以 gpt.md 的“极速模式 + 角色拆解”及 `agent_model_list_open_source.csv` 的模型清单为准，目标在 1-2 周内交付可演示的端到端链路。所有阶段均默认运行在单台腾讯云 GPU 服务器（God Box）上，通过 Docker Compose 编排 5 个模型服务 + Agent Core + Streamlit Demo。

## 阶段 1 (Day 1) - 环境、模型与许可

- [ ] **1.1 服务器与基础依赖**
  - 购买/启用 GN10X/GN7 GPU 云主机（单卡 ≥24GB 显存，gpt.md 推荐）并安装驱动、CUDA、Docker、NVIDIA Container Toolkit、docker-compose。
  - 配置 vLLM、llama.cpp、Redis、hf-mirror（供国内下载），写入 `README`。
- [ ] **1.2 模型资源拉取脚本**
  - 根据 CSV `download_command` 编写 `scripts/bootstrap_models.sh`，覆盖：dots.ocr、EVE/EVEscape、CADD v1.7、REVEL v1.3、ANNOVAR（提示需注册）、ClinicalBERT、BioMedLM、MedAlpaca、Qwen/Qwen3、Meta LLaMA-3。
  - 脚本执行后生成 `logs/model_audit.jsonl`（记录 `model`, `command`, `sha256`, `license_excerpt`）。
- [ ] **1.3 许可核查与兜底**
  - 将 CSV `license_excerpt` 写入 `docs/licenses.md`，并在 `.env` 中加入 `*_LICENSE_CONFIRMED=true/false`。
  - 若部分模型暂无法下载，配置 fallback：PaddleOCR、BioBERT + rules、HuatuoGPT-II、Qwen1.5-14B、Qwen2.5-32B。
- [ ] **1.4 项目骨架**
  - 初始化 `services/{ocr,gene,medical,intervention,dialogue}`、`agent_core/`, `demo/`, `scripts/`。
  - 创建统一 `pyproject.toml` 或 `requirements.txt`，并提供 `Makefile`/`justfile` 帮助启动、测试、格式化。

## 阶段 2 (Day 2-4) - 核心模型服务化

- [ ] **2.1 OCR Service（dots.ocr + PaddleOCR）**
  - FastAPI `POST /ocr` → 优先使用 dots.ocr（来自 HF），并输出 `engine`、`model_version`；若 `engine=dots.ocr` 失败则切换 PaddleOCR。
  - 提供 `scripts/smoke_ocr.py` 与示例图片。
- [ ] **2.2 Gene Service（EVE/CADD/REVEL）**
  - 解析 VCF → 调用 ANNOVAR → 查询 CADD/REVEL/EVE 得分 → 组合 `score_sources` → BioMedLM/GenSLM 生成摘要。
  - 附带 `rules.json` + BioBERT fallback 与 Demo VCF、CLI 示例，结果写入 `./data/results/{job}/gene.json`。
- [ ] **2.3 Medical Service（ClinicalBERT + BioMedLM/MedAlpaca）**
  - 接收 OCR Markdown → ClinicalBERT 抽取 → BioMedLM/MedAlpaca 生成 `observations/diagnoses`；提供 Huatuo fallback。
  - 失败自动重试一次，日志写本地 JSONL，并在输出中记录 `mode`。
- [ ] **2.4 Intervention Service（MedAlpaca/BioMedLM + Qwen 兜底）**
  - 输入 Gene/Medical 摘要 → Prompt MedAlpaca/BioMedLM 生成 3-5 条建议（含 `evidence_refs`）。
  - 无主要模型时调用 Qwen1.5-14B 并标记 `mode=fallback_qwen`。
- [ ] **2.5 Dialogue Service（Qwen3/LLaMA3 via vLLM，Qwen2.5 兜底）**
  - 构建统一 Prompt 模板（引用 `score_sources`, `model_stack`）。
  - 首选 vLLM + Qwen3-Max / LLaMA3-70B；若显存不足启用 Qwen2.5-32B-AWQ，本地或 API。
  - 输出需自动附加免责声明并记录 `mode`、`model_id`、`latency_ms`。
- [ ] **2.6 Docker Compose**
  - 为 5 个服务编写最小 Dockerfile，并在 compose 中暴露端口、共享 `.env`、`./data`、`./logs`、`./models` 卷；对 vLLM 服务配置 GPU/显存限制。

## 阶段 3 (Day 5-6) - Agent Core、并行与数据

- [ ] **3.1 Agent Core API**
  - `POST /pipeline/run`：处理上传、触发 OCR/Gene/Medical → 调用 Intervention → Dialogue。
  - 输出 job 状态（queued/running/succeeded/failed），写入 `run_summary.jsonl` 并携带 `model_stack`。
- [ ] **3.2 并行、重试与降级**
  - OCR/Gene/Medical 并行执行，失败时自动重试一次；若仍失败，设置 `available=false` 并记录 `mode`。
  - Dialogue 阶段若仅有 Medical/Gene 单侧数据，Prompt 需动态调整并在回复中说明。
- [ ] **3.3 数据缓存与重放**
  - 将上传文件缓存到 `./data/raw/`，中间结果存 `./data/results/`；提供 `scripts/replay.py` 复用缓存数据重放整条链路。
- [ ] **3.4 元数据与许可跟踪**
  - 加载 CSV，将 `recommended_version`、`license_excerpt` 注入各服务响应，UI 可展示来源。
  - `logs/model_usage.jsonl` 记录每次推理所用模型，以便后续审核。

## 阶段 4 (Day 7) - Streamlit Demo 与交付

- [ ] **4.1 Demo UI**
  - 上传区域（VCF + 报告 + 可选文本 + “加载示例数据”）。
  - 处理状态面板：依序显示 OCR / Gene / Medical / Intervention / Dialogue 的状态、耗时、模型版本。
  - 结果展示：
    - JSON 折叠查看（Gene/Medical/Intervention），附 `score_sources`、`model_stack`。
    - 对话回复卡片（含 `risk_level`, `mode`, `latency_ms`）。
- [ ] **4.2 体验与运维**
  - “重新运行”按钮复用前一次上传；Log Viewer 显示 `run_summary.jsonl` 最近 5 条记录。
  - README 中提供：环境准备、bootstrap 脚本执行、显存检查、常见问题（模型下载、显存不足、vLLM 调优、API 降级）。
- [ ] **4.3 可交付产物**
  - `docker-compose up` 一键启动所有服务 + Demo。
  - 输出一次完整运行的样例 JSON，验证流水线可用，并附 `model_audit.jsonl`。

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

完成以上阶段后，即可达到“可演示的最小链路”目标，再依据反馈决定是否恢复原计划中的完整功能。
