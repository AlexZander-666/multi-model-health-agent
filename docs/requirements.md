# MVP 需求文档

本文件将原始大而全的需求压缩为可在 1-2 周内交付的最小可行版本，并依据 `gpt.md` 与 `agent_model_list_open_source.csv` 提供的模型清单进行系统性补强，确保后续实现与审查材料一致。

## 原始需求摘要
来自最初客户沟通的需求如下，用于锁定 MVP 的基本目标：
1. 一个模型专门处理用户的基因 VCF 数据，并按照基因影响度排序结果。
2. 一个模型专门处理用户的医疗/报告数据，并按照疾病严重程度排序。
3. 整合 dots.ocr 将用户上传的报告解析成 Markdown，再由医疗模型分析 Markdown，提取关键信息。
4. 第四个模型负责生成各类干预（饮食、休息等）。
5. Gene 与 Medical 模型的输出输入到干预模型中，生成针对性的建议。
6. 第五个模型（参数量大于前四个）负责对话润色，将前四个模型的输出融合后与用户交互。
7. 前四个模型以准确性为优先，第五个模型则重视指令跟随度。
8. 需要调研可本地化部署的开源模型，确保所有环节都能在本地完成。

## 1. 目标与范围
- **目标**：跑通“用户输入 -> Agent 回复”的全链路演示，验证五个模型的协同价值。
- **范围**：仅覆盖单台 GPU 服务器（God Box）上的 Docker Compose 部署，包含 OCR、Gene、Medical、Intervention、Dialogue 五个服务 + 一个 Agent Core + 一个 Streamlit Demo。
- **不在范围**：K8s、HITL Console、审计 HMAC、KMS、数据驻留策略、专家评审流程、复杂 RAG 验证、合规审批与大规模监控系统。

## 2. MVP 原则
1. **单机部署**：所有组件运行在同一台 GPU 服务器，通过 Docker Compose 编排，容器间使用 HTTP 调用。
2. **轻量依赖**：只允许本地文件系统、Docker、FastAPI、Redis（可选缓存）等常规开源依赖，禁止额外云服务。
3. **文本日志**：统一写入 `./logs/*.jsonl`，不做 HMAC 或 CLS 投递，字段包括 service、level、message、payload、ts。
4. **免责声明内嵌**：所有用户可见界面与回复统一追加“仅供测试，不构成医疗建议”。
5. **无 HITL 阻断**：高风险场景只需在 JSON 中打 `risk: "critical"`，日志告知即可，不触发人工流程。
6. **模型权重就绪即可**：允许使用官方 Int4 量化或 API，重点是接口打通而非自研训练。
7. **Schema 精简**：字段只保留演示所需（基因/疾病摘要、建议文本、时间戳），EvidenceRef 使用简单数组结构。
8. **错误兜底**：当上游失败时 Agent Core 给出“暂时无法生成”的降级提示，保持流程可演示。
9. **显存目标**：硬件基线为单卡 24GB 显存（GN7/GN10X）。所有模型均需支持 Int4 量化或 API 调用以适配此资源，Dialogue 服务优先使用 vLLM/vCUDA Offload 方案降低显存占用。

### 2.1 模型与资源基线（gpt.md + agent_model_list_open_source.csv）
> 说明：下列矩阵直接来自 `gpt.md` 中的五角色拆解与 CSV 中的下载指引，用于约束每个服务必须至少落地 1 套可获取的开源模型，并在 README/配置中记录来源。

| 服务/角色 | 推荐模型与数据 | 获取方式（来自 CSV `download_command`） | 许可/备注 |
| --- | --- | --- | --- |
| Gene Pipeline | EVE/EVEscape、CADD v1.7、REVEL v1.3、ANNOVAR、GenSLM 或 BioMedLM 2.7B（用于自然语言解释） | `git clone https://github.com/OATML/EVE.git`；`wget -c "https://cadd.gs.washington.edu/download/CADD/v1.7/whole_genome_SNVs.tsv.gz"`；`wget -c "https://sites.google.com/site/revelgenomics/downloads/revel-v1.3_all_chromosomes.zip"`；ANNOVAR 官网注册下载 | EVE/CADD/REVEL/ANNOVAR 均受各自许可约束，CADD/REVEL 限制商业使用，ANNOVAR 需注册；BioMedLM 受 BigScience OpenRAIL-M 条款约束 |
| Medical Pipeline | ClinicalBERT（抽取编码）+ BioMedLM / MedAlpaca 7B（严重度解释），中国语境可接 HuatuoGPT-II（现有资产） | `git clone https://github.com/EmilyAlsentzer/clinicalBERT.git`；`git clone https://huggingface.co/stanford-crfm/BioMedLM`；`git clone https://huggingface.co/medalpaca/medalpaca-7b` | ClinicalBERT MIT License；BioMedLM/MedAlpaca 需遵循模型卡，对外不可称为医疗诊断 |
| OCR Pipeline | dots.ocr（优先）或 PaddleOCR（兜底，兼容 gpt.md 的 MVP 快速策略） | `git clone https://huggingface.co/rednote-hilab/dots.ocr`（需 `trust_remote_code`）或使用 PaddleOCR 镜像 | MIT License；需 GPU 支持及多语能力 |
| Intervention Generator | MedAlpaca 7B / BioMedLM 2.7B（带 RAG 钩子），保留 Qwen1.5-14B-Chat Int4 的 fallback（沿用 gpt.md 极速策略） | 同上 | 需在 prompt 中注明“仅供测试”并附证据引用；Qwen 家族需遵循阿里许可 |
| Dialogue Service | Qwen3-Max（首选）或 Meta LLaMA-3 70B Instruct；若资源有限，保留 Qwen2.5-32B-Instruct-AWQ 方案 | `git clone https://github.com/QwenLM/Qwen3` + `git clone https://huggingface.co/meta-llama/Meta-Llama-3-70B`，再使用 vLLM/llama.cpp | Qwen/LLaMA 均需在部署前完成许可核查，禁止未授权商用 |
| Helper Tools | llama.cpp、vLLM、hf-mirror、Redis | `git clone https://github.com/ggml-org/llama.cpp.git && make`；`pip install vllm` | Helper 工具均为 MIT/Apache，hf-mirror 仅做网络镜像 |

> 额外要求：所有下载命令应写入 `scripts/bootstrap_models.sh`，并在 `.env` 中标注模型版本/模式（local/api）。

## 3. 功能需求

### 3.1 通用输入/输出
- 支持下列输入路径：
  1. 上传 1 份基因 VCF（最多 10MB）。
  2. 上传 1-3 张体检/化验单 JPG/PNG/PDF（单个 ≤ 10MB）。
  3. 可选上传 1 份 Markdown/纯文本医疗记录。
- 系统输出：
  - Gene、Medical、Intervention 服务各自的 JSON 结果文件，字段需包含 `model_stack`、`score_sources` 等来源信息。
  - Dialogue 服务返回一段自然语言回复，附带 JSON 结构供 UI 展示。
- 输入/输出均通过 REST API + JSON 实现；文件上传使用 `multipart/form-data`。

### 3.2 OCR Service（dots.ocr 优先, PaddleOCR 兜底）
- **接口**：`POST /ocr`，Body 支持图片文件或 Base64 字符串。
- **流程**：默认使用 **dots.ocr** 将报告解析为 Markdown（含表格、公式、reading-order）；若 `DOTS_AVAILABLE=false` 则回退到 PaddleOCR（兼容 `gpt.md` 极速计划中的现有实现）。输出需注明 `engine: dots.ocr | paddleocr`。
- **验收**：
  1. JPG/PNG/PDF 任一格式可被解析，耗时 < 10 秒/页（dots.ocr GPU 模式）。
  2. 若平均置信度 < 0.6 或 dots.ocr 失败，返回 `{ "status": "needs_reupload", "engine": "dots.ocr" }` 并提示用户重新上传。
  3. Markdown 必须保留表格语法与单位，额外输出 `model_version`（来自 `agent_model_list`）。

### 3.3 Gene Service（EVE/CADD/REVEL + BioMedLM）
- **接口**：`POST /gene`，Body = VCF 文件。
- **流程**：
  1. 使用 ANNOVAR 或等效解析器提取 `chr,pos,ref,alt,gene`。
  2. 通过本地 CADD v1.7 / REVEL v1.3 / EVE (EVEscape) 生成多源评分，记录于 `score_sources`。
  3. 对未命中规则的 VUS，调用 BioMedLM/GenSLM 生成文本总结，并附 `impact_level`。
  4. 为 MVP 演示保留原 `rules.json + BioBERT` 的 fallback（`mode=mvp_legacy`）。
- **验收**：
  1. 支持 GRCh37/38，两类 reference 在输出中写明；无法识别时报错 `GENE_UNSUPPORTED_REFERENCE`。
  2. 输出字段新增 `score_sources`、`model_stack`, `tool_versions`，以及 CSV 表中要求的许可证提示。
  3. 单样本 1000 个变异在 5 分钟内完成，且 `generated_at` 精确到秒。
  4. 数据落地本地 JSON（供 Agent Core 读取），并保留下载命令及 Hash（来自 CSV）在元数据中。

### 3.4 Medical Service（ClinicalBERT + BioMedLM/MedAlpaca，Huatuo 兜底）
- **接口**：`POST /medical`，Body = Markdown/Text。
- **流程**：
  1. 使用 ClinicalBERT / Bio+ClinicalBERT 进行实体抽取和严重度特征编码。
  2. 将结构化结果输入 BioMedLM / MedAlpaca 生成 `observations`、`diagnoses` 描述；若部署受限，允许落回 HuatuoGPT-II Int4（沿用旧实现）。
  3. 输出 JSON：`patient_id`, `observations`, `diagnoses`, `generated_at`, `model_stack`, `source_docs`。
- **验收**：
  1. 支持直接使用 OCR 的 Markdown 输出；需在 `source_docs` 中记录 OCR job-id + engine。
  2. 当推理失败时返回 `MEDICAL_MODEL_ERROR`，Agent Core 可重试一次；若 fallback 被触发需记录 `mode=fallback_huatuo`。
  3. 输出中若缺失单位，`unit=null` 且 `confidence="low"`，同时写明 `reason`。

### 3.5 Intervention Service（MedAlpaca/BioMedLM + Qwen 兜底）
- **接口**：`POST /intervention`，Body 包含 `gene_summary` 与 `medical_summary`。
- **流程**：
  1. 以 MedAlpaca 7B 或 BioMedLM 作为生成核心，Prompt 中嵌入 `EvidenceRef` 模板。
  2. 若模型未就绪则回退到 Qwen1.5-14B-Chat Int4（与 gpt.md 极速策略一致），并在输出中标记。
  3. 允许预留 RAG Hook，占位字段 `retrieval_refs` 可为空数组。
- **验收**：
  1. 输出结构：`interventions[]`（含 category, recommendation_text, priority, reason, risk_flag, evidence_refs）。
  2. 至少生成 3 条建议；若 Gene/Medical 缺失，需在 `reason` 中说明使用了单侧输入。
  3. 返回 `model_stack` 与 `generated_at`，并记录使用的下载命令/版本（来源 CSV）。

### 3.6 Dialogue Service（Qwen3/LLaMA3 首选，Qwen2.5 Int4 兜底）
- **接口**：`POST /chat`，Body = `user_query`, `context`（Gene/Medical/Intervention JSON）。
- **流程**：
  1. 首选在本地使用 vLLM 服务化 Qwen3-Max 或 LLaMA-3 70B Instruct（量化后可落在多卡/单卡 24GB 环境）。
  2. 若硬件不足，回退到 Qwen2.5-32B-Instruct-AWQ（gpt.md 提示的 24GB 方案）；必要时切换 API 模式并写明 `mode=api`。
  3. Prompt 模板需引用 Gene/Medical/Intervention 的 `score_sources` 与 `model_stack`，结尾追加免责声明。
- **验收**：
  1. 必须在回复结尾添加：“以上内容仅供测试，不构成医疗建议”。
  2. 返回 JSON 包含 `reply`, `risk_level`, `model_id`, `mode`, `latency_ms`, `context_meta`。
  3. 超时 (>60s) 返回 `DIALOGUE_TIMEOUT`，并记录当前推理模式与所用模型版本。

### 3.7 Agent Core
- **实现**：Python FastAPI 或脚本均可。
- **职责**：
  1. 接收上传请求，将文件写入本地 `./data/raw/`，校验文件大小与类型。
  2. 并行调用 OCR/Gene/Medical，收集 JSON 结果；调用前读取 `agent_model_list_open_source.csv`，将 `recommended_version` 写入每个请求的上下文。
  3. 将摘要传入 Intervention，再将全部上下文传入 Dialogue。
  4. 对每一步结果追加 `status` 字段，供前端展示进度，并写 `run_summary.jsonl`。
  5. 当某个服务失败：给出降级提示（例如“基因结果暂缺，只基于医疗数据回答”）。

### 3.8 Streamlit Demo
- **功能**：
  1. 页面顶部展示免责声明及当前 `model_stack`。
  2. 文件上传区（VCF + 影像/报告 + 文本）。
  3. 处理状态列表（OCR/Gene/Medical/Intervention/Dialogue），展示 `status/duration/model_version`。
  4. JSON 结果可折叠查看，右侧展示 Dialogue 回复并标注 `mode`（local/api）。
  5. 单键“重新运行”按钮，直接复用上一次上传的缓存文件；“加载示例”按钮使用内置 demo 数据。

## 4. 数据结构（MVP 精简版）

### 4.1 GeneAnalysisOutput
```json
{
  "sample_id": "string",
  "reference_genome": "GRCh38",
  "variants": [
    {
      "gene": "BRCA1",
      "variant_id": "chr17:43044294A>T",
      "impact_level": "high|medium|low",
      "score": 0.87,
      "summary": "简要结论",
      "score_sources": ["CADD v1.7", "REVEL v1.3", "EVEscape"],
      "evidence_refs": ["ClinVar:XXXX", "PMID:YYYY"]
    }
  ],
  "generated_at": "2025-01-01T10:00:00Z",
  "model_stack": ["EVEscape", "CADD", "BioMedLM"],
  "tool_versions": {"annovar": "2025-01-01", "cadd": "v1.7"},
  "mode": "default|mvp_legacy"
}
```

### 4.2 MedicalAnalysisOutput
```json
{
  "patient_id": "anon-001",
  "observations": [
    {"name": "血糖", "value": 8.2, "unit": "mmol/L", "is_abnormal": true, "confidence": "high", "source": "ocr"}
  ],
  "diagnoses": [
    {"name": "2 型糖尿病风险", "severity": "high", "reason": "多项血糖相关指标偏高"}
  ],
  "generated_at": "2025-01-01T10:05:00Z",
  "model_stack": ["ClinicalBERT", "BioMedLM"],
  "source_docs": ["ocr_job_123"],
  "mode": "default|fallback_huatuo"
}
```

### 4.3 InterventionOutput
```json
{
  "interventions": [
    {
      "category": "diet",
      "recommendation_text": "每天控制精制糖摄入...",
      "priority": "high",
      "reason": "结合基因和血糖异常",
      "risk_flag": "medium",
      "evidence_refs": ["WHO 2023", "PMID:12345"]
    }
  ],
  "retrieval_refs": [],
  "generated_at": "2025-01-01T10:06:00Z",
  "model_stack": ["MedAlpaca"],
  "mode": "default|fallback_qwen"
}
```

### 4.4 DialogueResponse
```json
{
  "reply": "自然语言回答...以上内容仅供测试，不构成医疗建议",
  "risk_level": "critical|high|medium|low",
  "context_meta": {"token_estimate": 2000, "source_models": ["gene_mvp@1", "med_mvp@1"]},
  "model_id": "Qwen3-Max|LLaMA3-70B|Qwen2.5-32B",
  "mode": "local|api",
  "latency_ms": 23000
}
```

## 5. 非功能需求
1. **性能**：整条链路（OCR+Gene+Medical+Intervention+Dialogue）在单次请求下 15 分钟内完成；OCR / Gene / Medical 单项失败可重试 1 次；Dialogue 在 60s 内返回或给出降级提示。
2. **可观测性**：每个服务输出结构化日志到本地文件，Agent Core 额外记录 `run_summary.jsonl`，日志字段需包含 `model_id`、`mode`、`latency_ms`。
3. **配置管理**：所有服务的 `model_path`、`port`、`max_workers` 写在 `.env` 或 `docker-compose.yml` 中，禁止硬编码绝对路径；`agent_model_list_open_source.csv` 需由启动脚本解析并注入配置。
4. **测试**：为每个服务提供 1 份最小单元测试或示例脚本，确保能在 README 指引下重放完整流程；Gene Pipeline 需额外提供评分汇总脚本以验证 EVE/CADD/REVEL 的组合逻辑。
5. **安全性（MVP）**：
   - 系统级鉴权可以先硬编码 API Key 或直接信任本地 UI。
   - 所有导出的 JSON 中去除明显 PII（如姓名、身份证号）。
   - 明确“内部演示数据，不上传真实病例”的提醒。
   - 每个模型在首次加载前必须核查许可证，并在 `logs/model_audit.jsonl` 中记录核查时间（来自 CSV `license_excerpt`）。
6. **硬件基线**：优先使用 gpt.md 推荐的 GN10X (A10 24GB) 或 GN7 机型；在 README 中列出 vLLM/llama.cpp 的显存测量方法与 4-bit 量化指引。
7. **网络/下载**：提供 `hf-mirror` 替换说明，并在 bootstrap 脚本中检测断点续传（`wget -c`）。

## 6. 成功判定
- Demo 显示：上传 VCF + 化验单 → 可视化展示 Gene/Medical/Intervention 结果 → 用户提问得到润色回复（含模型来源）。
- 所有模型服务可独立通过 `curl` 或 `pytest` 最小用例，日志无阻塞性报错。
- 文档、脚本及 `docker-compose` 在新服务器上 1 天内可完成部署，并包含模型下载记录与许可备注。

## 7. 削减项（记录自原版需求）
为加速 MVP，本版本明确不做以下内容：
- HITL 控制台、风险队列、SMS 告警。
- HMAC 审计、证据快照、COS/CLS/KMS 集成。
- 全量 FHIR/HL7 支持，仅处理 Markdown/Text。
- 自动化测试覆盖 80% 以上、Prompt Injection 防护、门禁流水线。
- 专家评审、合规签字、隐私授权 API、数据删除流水线。
- K8s/Terraform/IaC、Prometheus/Grafana、大规模 Failover Controller。

上述内容在进入正式产品化阶段再恢复。本 MVP 仅关注“能够跑起来并验证价值”。
