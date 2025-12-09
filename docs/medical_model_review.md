# 医疗模型审查与替换建议

## 快速结论
- `pipelines/medical.py` 仅用正则提取血糖/血压/体温并按关键词返回诊断，没有加载任何模型；`MEDICAL_MODEL_STACK` 只是字符串标签，现实现与设计文档/README 所述的 ClinicalBERT + BioMedLM/MedAlpaca 完全不一致。
- `docs/腾讯云部署功能说明.md` 已明确这是占位实现；继续用作“医疗模型”会带来准确性、合规性和披露失实风险。
- `agent_model_list_open_source.csv` 中的 BioMedLM 受 BigScience OpenRAIL-M 约束，禁止用于提供医疗建议且商业受限；MedAlpaca 也为 CC 协议（需确认是否非商用）。如果要面向真实医疗场景，需要换成许可证更明确且对医疗任务有实测表现的模型。
- 建议落地一个双阶段方案：实体/指标抽取用轻量编码模型，严重度排序与解释用中文/多语医疗指令模型，并保留 `mode=mvp_legacy` 规则兜底以兼容现有测试。

## 现状梳理
- 代码路径：`pipelines/medical.py` 只匹配 `血糖/血压/体温` 数值，未使用 `source_docs`，也没有推理错误兜底；`services/medical.py` 只是转发；`tests/test_services.py` 只验证字段存在。
- 文档对齐：`docs/腾讯云部署功能说明.md` 第 3 节已标注 “正则 + 关键词”，与 README/requirements/design 中的模型描述不符。
- 配置：`.env.example` 默认 `MEDICAL_MODEL_STACK=ClinicalBERT,BioMedLM`，但未被代码加载；`agent_model_list_open_source.csv` 里的 `medical_structured_model`/`medical_unstructured_model` 目前只是下载指引。
- 许可：BioMedLM (OpenRAIL-M) 禁止用于提供医疗建议且需遵守非伤害条款；ClinicalBERT MIT 但只在英文临床笔记上预训练；MedAlpaca 需确认 CC 协议是否允许商业；HuatuoGPT-II 兜底逻辑未实现。

## 适用性/风险评估
- **准确性不足**：规则无法处理多单位、上下文或中文自由文本，严重度判断固定且不可解释。
- **场景覆盖弱**：只支持极少数指标；对 OCR 质量和自述症状无鲁棒性；不支持多语言。
- **合规披露风险**：对外宣称 ClinicalBERT/BioMedLM 但实际上未加载，容易引发审计问题。
- **许可证限制**：即便接入 BioMedLM/MedAlpaca，也需要确认非商用限制与“不得用于医疗建议”条款，当前实现未记录许可检查结果。

## 可替换模型选项（按落地成本与适用性排序）
1. **中文优先、轻量双阶段（推荐起步）**
   - 抽取/分类：`BioClinicalBERT` 或 `microsoft/BiomedNLP-PubMedBERT-base-uncased-abstract-fulltext`（均可 CPU/GPU，MIT/Apache 许可，适合做症状/指标 NER + 严重度分类）。中文指标可通过少量标注做 LoRA 适配。
   - 解释/排序：`HIT-HuatuoGPT2-7B`（Apache-2.0，需再次核对模型卡）或 `Qwen2.5-7B-Instruct` 加医学 LoRA；两者均支持中文指令，显存 16–24GB 可运行或量化。
   - 优势：许可证清晰，可在本地跑通；易与现有 FastAPI/Transformers 接口对接。
2. **英文/科研场景高质量**
   - 抽取：同上（BioClinicalBERT/PubMedBERT）。
   - 解释：`meditron-7b/70b`（基于 Llama-2，强于医学 QA，但 Llama 2 许可限制商业），或 `microsoft/BioGPT-Large`（MIT，需评估生成质量）。
   - 适用：海外科研/非商业 Demo，可在 `.env` 中声明 `mode=meditron` 并在 UI 提示非商用。
3. **通用大模型 + 医疗 LoRA**
   - 使用 `Qwen2.5-14B-Instruct` 或 `Llama-3-8B/70B` 加医学指令 LoRA（公开数据如 MedDialog/CMeEE/CMADE），在推理时组合抽取模型输出 + LoRA 生成解释。
   - 优势：中文/英文双语，指令跟随度高；需在部署时明确 Qwen/Llama 许可并记录到 `logs/model_audit.jsonl`。

## 集成建议（下一步研发）
- 在 `pipelines/medical.py` 引入真实推理路径：加载抽取模型做指标/症状识别 → 调用生成模型排序/解释；保留现有规则为 `mode=mvp_legacy`。
- 增加配置项：`.env.example` 新增 `MEDICAL_MODEL_PATH`、`MEDICAL_GENERATOR_MODEL_PATH`、`MEDICAL_MODE`（local/api/legacy），并在 `/health` 返回实际加载的模型和许可来源。
- 日志与审计：在 `shared/logs.py` 记录模型 ID、许可证检查结果；`scripts/bootstrap_models.sh` 增加新模型的下载命令与 SHA。
- 测试：为 `tests/test_medical` 增补两类用例（中文体检单 + 英文出院小结），断言 `is_abnormal`/`severity` 合理且 `model_stack` 反映真实模型；对推理失败路径添加兜底断言。
- UI/文档：README 与 Streamlit 标注当前模式（legacy/LLM）、许可证限制和免责声明，避免对外误导。

## 验收建议
- 在公开数据集（如 CMeEE/CHIP-CTC 中文指标抽取、i2b2/MedNLI 英文临床推理）上跑一次校验，记录 F1/准确率基线。
- 统计端到端耗时（含模型加载）并确保在 24GB GPU 上 `SERVICE_TIMEOUT_SECONDS` 配置下可完成；必要时提供量化或 API 模式切换说明。
- 在 `logs/model_audit.jsonl` 中记录新模型的许可检查与下载命令，保持与现有审计流程一致。
