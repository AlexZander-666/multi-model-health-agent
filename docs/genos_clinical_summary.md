# Genos 基因风险与确诊疾病总结指引

> 结合项目现有流水线（`agent_core` + `services/*` + `pipelines/*`）、BGI-HangzhouAI [Genos-1.2B](https://github.com/BGI-HangzhouAI/Genos) 模型，以及 Google Scholar MCP 提供的论文证据，生成同时覆盖**已确诊疾病**与**基因检测风险预警疾病**的总结、文献证据与干预建议，供内部测试/报告生成使用（默认附带“仅供测试，不构成医疗建议”免责声明）。

## 输入与数据源

- **临床/体检确诊信息（Medical Service）**  
  - 来源：`pipelines/medical.py` → `MedicalAnalysisOutput`（`diagnoses` 列表含 `name/severity/reason`，`observations` 列表含指标与异常标记）。  
  - 获取方式：`POST /pipeline/run` 时提交体检/就诊文本或 OCR 结果，`services/medical.py` 解析并调用管线。

- **基因风险信息（Gene Service, Genos 模式）**  
  - 来源：`pipelines/gene_genos.py` → `GeneAnalysisOutput`（`variants` 为 `GeneVariant`，含 `gene/variant_id/impact_level/score/summary/score_sources/evidence_refs`，全局字段含 `model_stack/score_sources/mode`）。  
  - 运行模式：`.env` 设定 `GENE_MODE=genos`，`GENOS_MODE=api|local`，对应云端 API 或本地模型；`GENOS_API_TOKEN`/`GENOS_MODEL_PATH` 需按 `docs/GENOS_INTEGRATION.md` 配置。

- **文献证据（Google Scholar MCP）**  
  - 数据源：通过 Google Scholar MCP 服务器搜索疾病名/变异位点/基因名，筛选可公开获取的 PDF 链接。  
  - 约束：仅取近 5–8 年、临床相关的论文；优先有全文 PDF 的结果，记录 `title/url/pdf_url/year/source`。  
  - 调用方式：在组合层以结构化 Query（如 `{condition} clinical management PDF` 或 `{gene} {variant_id} pathogenicity study PDF`）向 MCP 发起检索，返回前 3–5 个结果并去重。

## 目标输出结构（示例 JSON）

```json
{
  "job_id": "20241208-001",
  "confirmed_conditions": [
    {
      "name": "2 型糖尿病",
      "severity": "high",
      "evidence": ["空腹血糖 8.7 mmol/L，来源：体检报告第 2 页"],
      "interventions": [
        "建议复查 HbA1c/空腹血糖，按医嘱评估口服降糖药或胰岛素方案。",
        "饮食控制（低糖、控制总热量）、增加有氧运动，每周≥150 分钟。"
      ],
      "papers": [
        {
          "title": "Standards of Medical Care in Diabetes 2024",
          "url": "https://example.org/diabetes2024",
          "pdf_url": "https://example.org/diabetes2024.pdf",
          "year": 2024,
          "source": "Google Scholar MCP"
        }
      ]
    }
  ],
  "genetic_risk_conditions": [
    {
      "disease_risk": "乳腺癌/卵巢癌高风险",
      "gene": "BRCA1",
      "variant_id": "chr17:43045702:C>T",
      "impact_level": "pathogenic",
      "risk_level": "high",
      "evidence": [
        "Genos-1.2B 预测 Pathogenic，score=0.92；来源：genos-client",
        "参考 ClinVar/ACMG 注释（若可用）"
      ],
      "interventions": [
        "建议至临床遗传门诊进行进一步解读与家系咨询。",
        "遵循指南进行影像学筛查/肿瘤标志物随访；必要时安排确认性检测（NGS/MLPA）。"
      ],
      "papers": [
        {
          "title": "BRCA1 and BRCA2 pathogenic variants: clinical management update",
          "url": "https://example.org/brca",
          "pdf_url": "https://example.org/brca.pdf",
          "year": 2023,
          "source": "Google Scholar MCP"
        }
      ]
    }
  ],
  "summary": "患者存在已确诊的 2 型糖尿病，建议规范血糖控制与生活方式管理；基因检测提示 BRCA1 相关乳腺/卵巢癌高风险，需遗传咨询与定期筛查。文献证据见下方 PDF 链接。以上内容仅供内部测试，不构成医疗建议。",
  "generated_at": "2024-12-08T12:00:00Z",
  "model_stack": ["Medical-Stage1/2", "Qwen2.5-32B-Instruct", "Genos-1.2B-API"],
  "score_sources": ["临床文本抽取/规则", "LLM 排序与解释", "Genos-1.2B via DCS Cloud"],
  "mode": "genos_api"
}
```

## 生成流程（建议实现）

1. **数据聚合**  
   - 由 `agent_core` 将同一 `job_id` 下的医疗文本与 VCF 路径分别发送给 `medical` 与 `gene` 服务。  
   - `medical` 返回已确诊疾病（或高概率诊断）及原因；`gene` 在 `GENE_MODE=genos` 时使用 `_run_genos_api`/`_run_genos_local` 返回变异预测列表。

2. **风险分级与疾病映射**  
   - Genos 输出的 `impact_level` → 映射到 `risk_level`：`pathogenic/likely_pathogenic` → `high`，`uncertain` → `medium`，`likely_benign/benign` → `low`（可在组合层做过滤，低风险可不呈现）。  
   - 如有外部注释（ClinVar/ACMG/内部知识库），以 `variant_id` 关联疾病名称并填充到 `disease_risk`；无匹配时可仅呈现基因+变异级风险说明。  
   - 将 `GeneVariant.summary/score_sources/evidence_refs` 透传到展示层，便于审计。

3. **文献检索与证据补强（Google Scholar MCP）**  
   - 以疾病名、严重度、`gene/variant_id` 生成检索 Query，调用 Google Scholar MCP，过滤出带 PDF 的结果并按年份/相关度排序。  
   - 去重后为每个 `confirmed_conditions` 与 `genetic_risk_conditions` 附加 1–3 条 `papers`；如无 PDF，记录为空并在 UI 标注“未找到可公开 PDF”。  
   - 记录检索 Query、时间与选用的 `pdf_url` 到日志，便于复现。

4. **总结生成**  
   - 使用 Stage 3 生成模型（如 `Qwen2.5-32B-Instruct`，参考 `docs/medical_model_quality_best.md`）对结构化结果做融合：  
     - 输入：`confirmed_conditions`（含严重度、证据）、筛选后的 `genetic_risk_conditions`（含风险级别/证据）、患者基础信息（如有）。  
     - 约束：要求输出短摘要 + 干预要点，且必须追加“以上内容仅供测试，不构成医疗建议”。  
     - 模式：可在 `pipelines/medical.py` 增设 `mode=genos_summary` 路径，重用日志记录 `log_step(job_id, "summary", ...)`。

5. **干预生成规则**  
   - **确诊疾病**：优先用规则/知识库（如糖尿病/高血压/甲状腺等常见慢病）填充基础干预，再交由 LLM 微调表述；保留 `reason` 作为引用。  
   - **基因风险**：按风险级别出干预：  
     - `high`：推荐遗传门诊+确认性检测（NGS/MLPA）、家系咨询、指南化筛查。  
     - `medium`：提示定期体检/影像筛查、生活方式调整、复核资料或补充检测。  
     - `low`：可默认不展示，或仅存档在 `logs/gene.jsonl`。  
   - 所有干预需标注来源（指南/内部规则版本）以便审计。

6. **落地与审计**  
   - 日志：`logs/run_summary.jsonl`/`logs/gene.jsonl` 中记录 `job_id`、`model_stack`、`score_sources`、`mode` 与输入要点；确保含 Genos 字段。  
   - 文献检索：记录使用的 MCP 服务器名称、查询词、返回的 `pdf_url` 与选用理由；若外网不可用，返回空并标注“文献未检索到”。  
   - 配置校验：`.env.example` 中的 `GENE_MODE/GENOS_MODE/GENOS_API_TOKEN/GENOS_MODEL_PATH` 已存在，运行前需确认填写；`SERVICE_TIMEOUT_SECONDS` 可在本地模式下调高。  
   - 测试：`INLINE_SERVICES=true pytest -q` 需保持通过；如新增 `mode=genos_summary`，补充快照或字段断言，特别是 `model_stack`/`score_sources` 中包含 Genos。

## 快速应用模板（可直接用于 LLM Prompt 结构化输入）

```
已确诊疾病:
- {name} | 严重度: {severity} | 证据: {evidence} | 参考文献PDF: {papers[0].pdf_url}

基因风险预警:
- {disease_risk} | 基因: {gene} | 变异: {variant_id} | 风险: {risk_level} | 证据: {evidence} | 参考文献PDF: {papers[0].pdf_url}

请生成:
1) 简要总结（两句话内，覆盖确诊+基因风险+文献证据出处）；  
2) 干预要点（分项列出，优先依据指南/规则）；  
3) 每个病情模块化解释（名称、风险、关键证据、主要 PDF 链接）；  
4) 最后一行追加：以上内容仅供测试，不构成医疗建议。
```

## 参考与资源

- Genos 集成细节：`docs/GENOS_INTEGRATION.md`、`docs/GENOS_INTEGRATION_SUMMARY.md`，代码见 `pipelines/gene_genos.py`。  
- 模型与配置：`design.md` 中 Gene 设计表；`.env.example` 的 `GENE_MODE/GENOS_MODE` 段落。  
- 运行与健康检查：`scripts/health_check.py`、`tests/test_pipeline.py`（含 `model_stack`/免责声明断言）。  
- 文献检索：Google Scholar MCP（需外网），若不可用可暂时返回空列表并在 UI 中提示“未检索到可公开 PDF”。  
