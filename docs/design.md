# 设计文档：多模型健康 Agent (MVP)

> 本设计同步 gpt.md 的“角色拆解 + 极速策略”与 `agent_model_list_open_source.csv` 的模型来源，聚焦单台 24GB VRAM 服务器 + Docker Compose 的最小可行形态，所有重型合规、微服务、监控与 HITL 能力均延后。

## 1. 概述
- **目标**：在 1-2 周内跑通“上传 → 模型链路 → 对话回复”的端到端流程，用于内部演示。
- **部署形态**：单台腾讯云 GPU 服务器（GN7/GN10X）+ Docker Compose；无外部托管依赖。
- **核心组件**：Streamlit Demo、Agent Core、OCR Service、Gene Service、Medical Service、Intervention Service、Dialogue Service。
- **关键输出**：结构化 JSON（Gene/Medical/Intervention）+ 一条带免责声明的自然语言回复，所有 JSON 必须包含模型/数据来源元信息。

## 2. 关键决策 (Decision Log)
| 决策 | 理由 | 影响 |
| --- | --- | --- |
| dots.ocr 作为 OCR 首选，PaddleOCR 兜底 | gpt.md 推荐 dots.ocr 在表格/公式场景更稳，兼容多语；PaddleOCR 现成可跑 | 需打包两个镜像，Agent Core 按配置切换 |
| Gene Pipeline 采用 EVE/CADD/REVEL + BioMedLM 解释 | 对齐 gpt.md “传统评分器 + Bio-LLM”策略，输出可溯源 | 需要准备大文件（CADD/REVEL），并在 JSON 中记录 `score_sources` |
| Medical Pipeline 使用 ClinicalBERT + BioMedLM/MedAlpaca，Huatuo 仅作 fallback | 结合 CSV 中的 MIT 授权模型，兼顾中文 | 需在 GPU 内串行 BERT + LLM，并在降级时记录模式 |
| Intervention 改为 MedAlpaca/BioMedLM 主导，Qwen1.5-14B 作为现有兜底 | 避免单一 Qwen 依赖，满足 gpt.md “指南型模型”建议 | Prompt 需包含证据位，输出 `evidence_refs` |
| Dialogue 首选 Qwen3-Max / LLaMA3-70B，保留 Qwen2.5-32B Int4 方案 | 对齐 gpt.md 最新推荐，兼容 24GB 环境 | 需要 vLLM/llama.cpp 双栈准备，UI 显示当前模式 |
| 所有模型下载命令集中到 `scripts/bootstrap_models.sh` | 直接复用 CSV 的 `download_command`，方便审计 | 保障新同事在 1 天内完成模型准备 |

### 2.1 模型映射（gpt.md + CSV）
| 角色 | 主力模型 | Fallback | 关键文件 |
| --- | --- | --- | --- |
| OCR | dots.ocr (`rednote-hilab/dots.ocr`) | PaddleOCR v4 (Docker) | `services/ocr/models/dots`, `services/ocr/models/paddle` |
| Gene | **Genos-1.2B (API/Local)** + EVE/EVEscape + CADD v1.7 + REVEL v1.3 + ANNOVAR + BioMedLM 2.7B | BioBERT + `rules.json`（旧方案） | `models/Genos-1.2B`, `pipelines/gene_genos.py`, `data/gene/{cadd, revel, annovar}`, `services/gene/prompts` |
| Medical | ClinicalBERT + BioMedLM / MedAlpaca | HuatuoGPT-II Int4 | `services/medical/models/{clinicalbert, biomedlm}` |
| Intervention | MedAlpaca 7B / BioMedLM + RAG hook | Qwen1.5-14B-Chat | `services/intervention/prompts/base.txt` |
| Dialogue | Qwen3-Max or LLaMA-3 70B via vLLM | Qwen2.5-32B-AWQ via vLLM/API | `services/dialogue/models/` |
| Helper | llama.cpp、vLLM、Redis、hf-mirror | - | `docker/compose.yml`, `scripts/bootstrap_models.sh` |

## 3. 架构总览

### 3.1 组件关系
```mermaid
graph LR
    User((用户)) --> Streamlit[Streamlit Demo]
    Streamlit --> AgentCore[Agent Core]

    subgraph "Docker Compose (24GB VRAM)"
        AgentCore --> OCR[OCR Service\ndots.ocr/PaddleOCR]
        AgentCore --> Gene[Gene Service\nEVE+CADD+BioMedLM]
        AgentCore --> Medical[Medical Service\nClinicalBERT+BioMedLM]
        AgentCore --> Intervention[Intervention Service\nMedAlpaca/Qwen14B]
        AgentCore --> Dialogue[Dialogue Service\nQwen3/LLaMA3 via vLLM]
        OCR --> Medical
        Gene --> Intervention
        Medical --> Intervention
        Gene --> Dialogue
        Medical --> Dialogue
        Intervention --> Dialogue
    end

    Dialogue --> Streamlit
```

### 3.2 部署拓扑
- `docker-compose.yml` 中包含 7 个服务：`streamlit`, `agent_core`, `svc_ocr`, `svc_gene`, `svc_medical`, `svc_intervention`, `svc_dialogue`。
- 所有服务共享卷：
  - `./data/raw`（上传文件）
  - `./data/results`（模型输出）
  - `./logs`（JSONL 日志）
  - `./models`（权重与大文件）
  - `.env`（模型路径、API Key、服务端口）
- 模型权重（dots.ocr、CADD/REVEL、BioMedLM、MedAlpaca、Qwen 家族）通过 bootstrap 脚本同步，并在 compose 中以只读卷挂载。

### 3.3 模型获取与许可
- `scripts/bootstrap_models.sh` 按 CSV 顺序执行：EVE → CADD → REVEL → ANNOVAR（需人工下载）→ ClinicalBERT → BioMedLM → MedAlpaca → dots.ocr → Qwen/LLaMA。
- 每次执行记录日志 `logs/model_audit.jsonl`，字段含 `model`, `command`, `sha256`, `license`。
- README 中提供 hf-mirror 替换方式（来自 CSV 中的 helper_notes）。

## 4. 数据流
```mermaid
sequenceDiagram
    participant U as User
    participant UI as Streamlit
    participant Core as Agent Core
    participant OCR as OCR Service
    participant Gene as Gene Service
    participant Med as Medical Service
    participant Int as Intervention Service
    participant Dlg as Dialogue Service

    U->>UI: 上传 VCF + 图片 + 可选文本
    UI->>Core: POST /pipeline/run (附文件路径)

    par 并行推理
        Core->>OCR: POST /ocr (图片)
        OCR-->>Core: Markdown + 置信度 + engine

        Core->>Gene: POST /gene (VCF)
        Gene-->>Core: GeneAnalysisOutput (score_sources)

        Core->>Med: POST /medical (Markdown/Text)
        Med-->>Core: MedicalAnalysisOutput (model_stack)
    end

    Core->>Int: POST /intervention (gene_summary + medical_summary)
    Int-->>Core: InterventionOutput (evidence_refs)

    Core->>Dlg: POST /chat (用户问题 + 上述 JSON)
    Dlg-->>Core: DialogueResponse (mode/local api)

    Core-->>UI: 聚合结果 JSON
    UI-->>U: 展示进度、结果、对话
```
- **并行策略**：OCR/Gene/Medical 同时执行；Gene/Medical 输出 ready 之后才触发 Intervention。
- **降级策略**：若上游失败，Agent Core 在 Prompt 与 UI 中注明 `available=false`，Dialogue 回复 synched。

## 5. 服务设计摘要

### 5.1 OCR Service
- **默认**：基于 dots.ocr 的 FastAPI 封装，输出 Markdown + `avg_confidence` + `engine`。
- **兜底**：PaddleOCR 容器，通过环境变量 `OCR_ENGINE=paddleocr` 切换。
- **缓存**：解析结果写入 `./data/results/{job}/ocr.json`，并保留原始图片路径。

### 5.2 Gene Service
- **Pipeline**：VCF → ANNOVAR 注释 → CADD/REVEL/EVE 得分 → BioMedLM/GenSLM 生成摘要。
- **实现细节**：
  - 支持多进程批量评分（CADD/REVEL 为大表，需 mmap 或 SQLite 缓存）。
  - `score_sources` 由 CSV 中的 `recommended_version` 自动填充。
  - `mode=mvp_legacy` 时调用旧的 BioBERT + 规则引擎，方便对比。
- **输出**：`GeneAnalysisOutput`，含 `tool_versions`, `model_stack`, `mode`。

### 5.3 Medical Service
- **Stage 1**：ClinicalBERT 提取实体 + 置信度。
- **Stage 2**：BioMedLM/MedAlpaca 根据实体生成严重度排序；fallback 使用 HuatuoGPT-II。
- **Prompt**：遵循 gpt.md 的 severity 规则（critical/high/medium/low），并附 `source_docs`。
- **输出**：`MedicalAnalysisOutput` + `model_stack`。

### 5.4 Intervention Service
- **Prompt**：拼接 `gene_summary`, `medical_summary`, `risk_highlights`, 并要求输出 Evidence 引用。
- **模型**：MedAlpaca 7B / BioMedLM（本地加载）→ 若未准备完成，调用 Qwen1.5-14B。
- **RAG Hook**：预留 `retrieval_refs` 字段，暂时填空数组。

### 5.5 Dialogue Service
- **Engine**：vLLM（Qwen3/LLaMA3）或 API；`mode` 字段展示当前路径。
- **Prompt 模板**：引用 `score_sources` + `model_stack`，最后附加免责声明。
- **QoS**：设置 60s 超时，失败后返回标准降级文案。

## 6. Agent Core 设计
- `POST /pipeline/run`：写入文件、触发并行任务、生成 `job_id`。
- `GET /pipeline/{job_id}`：返回各阶段状态、耗时、模型版本。
- 状态机：`pending → running → completed/failed`，失败自动重试一次。
- 元数据：加载 `agent_model_list_open_source.csv` 填充 `model_stack`，并持久化到 `run_summary.jsonl`。
- 降级策略同需求文档。

## 7. Streamlit Demo 设计
- Header：免责声明 + 当前模型模式。
- File uploader：VCF + 图片 + 可选文本；支持“加载示例数据”。
- 状态面板：显示 OCR/Gene/Medical/Intervention/Dialogue 的 `status`、`duration`、`model_version`。
- 结果区域：左侧 JSON 折叠，右侧回答卡片（含 `risk_level`, `mode`）。
- Log Panel：渲染 `run_summary.jsonl` 最近 5 条记录。

## 8. 日志与运维 (MVP)
- **日志格式**：`{"service":"gene","step":"score","model":"EVEscape","mode":"default","status":"succeeded","duration_ms":830,"ts":"..."}`。
- **文件**：每个服务写 `./logs/<service>.jsonl`；Agent Core 写 `run_summary.jsonl`；Bootstrap 脚本写 `model_audit.jsonl`。
- **监控**：无 Prometheus，仅需提供 `scripts/metrics_snapshot.py` 统计失败率与平均耗时。

## 9. 模型下载与许可追踪
- 使用 CSV 的 `download_command` 生成 shell 脚本，支持 `hf-mirror`。
- 在 README 中列出每个模型的 `license_excerpt` 与限制，提醒 CADD/REVEL 仅限非商业用途，ANNOVAR 需注册。
- 记录 `sha256` 以便后续审计。

## 10. 未来扩展（非 MVP）
1. 文件存储迁移至 COS，并接入审计/访问日志。
2. 迁移至 TKE + API Gateway，恢复 KMS、CLS、Prometheus。
3. 引入 EvidenceRef Schema、证据快照与哈希校验。
4. 补充 HITL Console、风险队列、SMS/邮件告警。
5. 构建完备的 CI/CD、Prompt Injection 测试、Model Registry 门禁。

当前版本不实现上述内容，待 MVP 演示成功后再评估恢复顺序。
