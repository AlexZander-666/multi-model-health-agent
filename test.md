当前测试数据和模型的真实性
测试数据：

目前使用的是模拟数据（mock data）
VCF 文件只有一条简单的变异记录（TP53 基因）
医疗报告包含虚构的患者信息（用于测试 PII 脱敏功能）
模型情况： 项目使用的是真实的开源模型，但目前可能处于以下状态之一：

dots.ocr (1.7B) - 真实模型，用于 OCR 解析
EVE/CADD/REVEL - 真实的基因评分数据库（需要下载大文件）
BioMedLM (2.7B) - 真实的医疗语言模型
ClinicalBERT - 真实的临床文本模型
MedAlpaca (7B) - 真实的医疗干预模型
Qwen3/LLaMA-3 (70B) - 真实的大语言模型
对腾讯云实际部署的帮助
这个本地测试环境对你的实际部署非常有帮助：

1. 验证架构可行性
确认 Docker Compose 编排正确
验证服务间通信正常
测试 API 接口设计合理
2. 识别资源需求
了解各服务的内存/GPU 占用
评估模型加载时间
预估实际推理性能
3. 下一步建议
在腾讯云部署前需要做：

# 1. 下载真实模型（这是关键步骤）
chmod +x scripts/bootstrap_models.sh
./scripts/bootstrap_models.sh --dry-run  # 先预览
ALLOW_COMMERCIAL=true ./scripts/bootstrap_models.sh  # 实际下载
这会下载：

CADD v1.7 数据库（~几十GB）
REVEL 评分数据
各个真实模型权重
准备真实测试数据：

真实的 VCF 基因数据文件
真实的医疗报告图片/PDF
实际的用户问题场景
腾讯云部署时注意：

选择带 GPU 的实例（GN7/GN10X，至少 24GB VRAM）
配置足够的磁盘空间（模型文件很大）
设置正确的环境变量（.env 文件）
开放必要的端口（8000, 8501 等）
当前的本地测试相当于架构验证阶段，确保了整个流程能跑通。真正的模型效果需要下载完整模型后才能体现。