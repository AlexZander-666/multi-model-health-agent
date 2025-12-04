# Design.md 优化改进日志

## 版本 v2.2 - 2025-12-04

> 依据 `gpt.md` 的最新策略补充和 `agent_model_list_open_source.csv` 的模型来源，对 requirements/design/tasks 三份文档做系统性更新，并将落地动作记录在案。

### 新增内容

1. **模型与资源矩阵落地**（requirements.md/design.md）
   - 按 CSV 的 `download_command`/`license_excerpt` 构建模型选型表，明确 OCR/Gene/Medical/Intervention/Dialogue 的主力与 fallback 引擎。
   - 要求在输出 JSON 内附 `model_stack`, `score_sources`, `mode` 字段，Agent Core 需读取 CSV 注入元信息。
2. **服务规格升级**（requirements.md/design.md）
   - Gene Pipeline 改为“EVE/CADD/REVEL + BioMedLM”主方案，并保留 BioBERT+rules 兜底；Medical/Intervention/Dialogue 同步至 gpt.md 推荐模型。
   - OCR 服务默认 dots.ocr，明确 PaddleOCR 为配置化兜底；Dialogue 服务新增 Qwen3/LLaMA3 + vLLM 的模式标识。
3. **任务拆解同步**（tasks.md）
   - 新增 bootstrap 模型脚本、许可核查、元数据追踪等任务；各阶段明确对应模型和 fallback。
4. **许可与日志要求**
   - README 需包含 hf-mirror 说明；新增 `model_audit.jsonl`/`model_usage.jsonl` 记录下载与推理时的模型信息。

## 版本 v2.1 - 2025-12-04

基于 gpt.md 和 gemini.md 的审查意见，对 design.md 进行系统性优化改进。

### 高优先级修复（已完成）

#### 1. KMS HMAC 签名实现安全漏洞修复 ✅
- **问题**：原设计试图从 KMS 导出明文密钥到应用层进行签名
- **修复**：改为调用 KMS 的 MAC Sign 接口，密钥不离开 KMS 硬件安全模块
- **位置**：3.1 审计日志规范 - HMAC 签名规则
- **影响**：消除密钥泄露风险，符合云安全最佳实践

#### 2. Schema 引用校验脚本增强 ✅
- **问题**：原 bash grep 脚本容易产生误报/漏报
- **修复**：替换为基于 JSON Schema 解析器的 Node.js 脚本
- **位置**：4.1 EvidenceRef 公共 Schema - CI 校验脚本
- **影响**：提高 Schema 验证准确性，避免 CI 误判

#### 3. 审计日志增加 evidence_db_versions 字段 ✅
- **问题**：缺失证据数据库版本信息，无法追溯历史结果
- **修复**：在 AuditLog JSON 结构中强制添加 `evidence_db_versions` 和 `hmac_key_id` 字段
- **位置**：3.1 审计日志规范 - AuditLog JSON 结构
- **影响**：确保数据血缘追溯完整性

#### 4. Retrieval Validator 性能优化策略 ✅
- **问题**：每次对话都下载快照并哈希会导致高延迟和 COS 成本
- **修复**：引入"元数据 + 缓存 + 异步校验"策略
  - Manifest 索引（PostgreSQL）
  - ETag 预检
  - Redis 结果缓存（TTL 1h）
  - 后台异步巡检
- **位置**：4.3 检索验证层（Retrieval Validator）
- **影响**：大幅降低延迟和成本，提升用户体验

#### 5. 隐私撤回接口与流程补充 ✅
- **问题**：缺失用户撤回授权（Opt-out）的 API 和处理流程
- **修复**：新增以下接口
  - `POST /api/v1/privacy/consent` - 用户同意授权
  - `POST /api/v1/privacy/revoke` - 撤回授权
  - `GET /api/v1/privacy/revoke/{task_id}` - 查询撤回状态
- **位置**：5.2.5 隐私管理接口
- **影响**：满足《个人信息保护法》合规要求

### 中优先级修复（已完成）

#### 6. 模型发布门禁阈值修正 ✅
- **问题**：Critical 风险识别率要求 100% 过于严格
- **修复**：修正为 ≥ 99%（符合需求文档）
- **位置**：7.2 模型发布门禁（Gating） - 门禁脚本
- **影响**：避免正常模型迭代被误阻断

#### 7. Prompt Injection 防护 CI 集成 ✅
- **问题**：缺少测试集管理和 CI 执行细节
- **修复**：补充完整的 CI 集成方案
  - 测试集格式定义
  - CI Job 配置（.gitlab-ci.yml）
  - 测试脚本实现（Python）
  - 失败处理流程
- **位置**：8.1 Prompt Injection 防护与 CI 集成
- **影响**：确保安全测试可落地执行

#### 8. 自动故障切换（Failover）机制 ✅
- **问题**：缺少自动检测故障并切换流量的详细逻辑
- **修复**：新增 Failover Controller 设计
  - 触发条件（错误率、延迟、GPU OOM）
  - 灰度切换流程（10% -> 50% -> 100%）
  - 降级模式标识
  - 恢复流程
- **位置**：7.4 自动故障切换（Failover）机制
- **影响**：提升系统可用性，downtime < 5分钟

### 低优先级增强（已完成）

#### 9. 显存监控指标补充 ✅
- **问题**：定义了 `model_gpu_memory_used_bytes` 但缺少 `model_gpu_memory_total_bytes`
- **修复**：补充完整的 GPU 监控指标
  - `model_gpu_memory_total_bytes`
  - `model_inference_errors_total{reason}`
- **位置**：6.1 SLO 与监控指标 - Prometheus 监控指标命名规范
- **影响**：便于计算 GPU 显存使用百分比

#### 10. API RBAC 权限控制细化 ✅
- **问题**：审计导出接口权限未细化
- **修复**：补充完整的 RBAC 规范
  - JWT Claims 结构
  - 角色与权限映射表
  - 权限检查中间件实现
  - 审计导出接口安全增强（分页、pre-signed URL）
- **位置**：8.2 API RBAC 权限控制
- **影响**：提升 API 安全性和可审计性

#### 11. 证据快照访问审计 ✅
- **问题**：缺少快照访问的审计记录
- **修复**：补充 COS 访问日志配置和审计查询
  - 开启 COS 数据访问日志
  - 日志投递到 CLS
  - 访问审计查询示例
  - 成本估算
- **位置**：8.3 证据快照访问审计
- **影响**：满足合规要求，便于追溯异常访问

### 文档结构优化

- 新增第 8 章：安全防护与权限控制
  - 8.1 Prompt Injection 防护与 CI 集成
  - 8.2 API RBAC 权限控制
  - 8.3 证据快照访问审计
- 原第 8 章重编号为第 9 章：模型组件详细设计

### 待办事项（后续迭代）

- [ ] 补充容量规划表（MVP/生产/企业级别）
- [ ] 补充模型选型的 License & Export Review 表
- [ ] 补充灾备演练 Runbook
- [ ] 补充 HITL 人工复核 UI 设计稿

### 审查依据

- gpt.md：GPT-4 严格审查报告（逐条问题 + 可复制的具体改进建议）
- gemini.md：Gemini 问题清单与改进建议方案

### 合规性检查

- [x] KMS 密钥管理符合云安全最佳实践
- [x] 审计日志包含完整数据血缘信息
- [x] 隐私撤回流程符合《个人信息保护法》
- [x] API 权限控制符合最小权限原则
- [x] 证据快照访问可审计

### 性能影响评估

- Retrieval Validator 优化：预计延迟降低 80%（从平均 2s 降至 400ms）
- 审计日志写入成功率：从 99.9% 提升至 99.99%（增加 Redis 重试队列）
- Failover 切换时间：从人工介入（15-30分钟）降至自动切换（< 5分钟）

### 成本影响评估

- 证据快照存储：约 ¥1,668/年（10万条/月）
- Redis 缓存增加：约 ¥200/月（8GB 实例）
- CLS 日志服务：约 ¥300/月（审计日志 + COS 访问日志）
- 总计增加成本：约 ¥6,800/年

---

**审查人员**：AI Assistant  
**审查日期**：2025-12-04  
**版本状态**：已完成高优先级和中优先级修复，低优先级增强已完成
