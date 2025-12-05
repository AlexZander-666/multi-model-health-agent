# 腾讯云部署检查清单

本文档提供部署前的完整检查清单，确保系统能够顺利部署到腾讯云。

## 部署前检查

### 1. 环境准备 ✅

- [ ] Python 3.11+ 已安装
- [ ] Docker 和 Docker Compose 已安装
- [ ] NVIDIA Container Toolkit 已安装（如有 GPU）
- [ ] Git 已安装

### 2. 代码检查 ✅

- [x] 所有 `.dict()` 方法已更新为 `.model_dump()`
- [x] requirements.txt 包含所有必要依赖（包括 pydantic>=2.0.0）
- [x] 所有服务健康检查端点已实现
- [x] docker-compose.yml 包含健康检查配置
- [x] Dockerfile 包含所有必要的系统依赖

### 3. 配置检查 ✅

- [x] `.env.example` 包含所有必要的环境变量
- [x] `.env` 文件已创建（从 `.env.example` 复制）
- [ ] `HUGGINGFACE_TOKEN` 已配置（如需下载 gated 模型）
- [ ] `PII_SALT` 已设置为唯一值
- [ ] `ALLOW_COMMERCIAL` 已根据需要设置

### 4. 目录结构 ✅

- [x] `data/raw/` 目录存在
- [x] `data/results/` 目录存在
- [x] `logs/` 目录存在
- [x] `models/` 目录存在
- [x] `.gitkeep` 文件已添加到空目录

### 5. 测试检查 ✅

- [x] `tests/test_pipeline.py` - 端到端测试
- [x] `tests/test_services.py` - 服务单元测试
- [x] `tests/test_schemas.py` - Schema 验证测试
- [x] `tests/conftest.py` - 共享测试配置

### 6. 脚本检查 ✅

- [x] `scripts/bootstrap_models.sh` - 模型下载脚本
- [x] `scripts/download_helpers.sh` - 下载辅助函数
- [x] `scripts/deploy_tencent.sh` - 腾讯云部署脚本
- [x] `scripts/health_check.py` - 健康检查脚本
- [x] `scripts/validate_project.py` - 项目验证脚本
- [x] `scripts/metrics_snapshot.py` - 指标快照脚本
- [x] `scripts/replay.py` - 任务重放脚本

## 部署步骤

### Day 0: 环境准备

```bash
# 1. 更新系统
sudo apt-get update && sudo apt-get upgrade -y

# 2. 安装 Docker
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER
newgrp docker

# 3. 安装 Docker Compose (如未包含)
sudo apt-get install docker-compose-plugin

# 4. 安装 NVIDIA Container Toolkit (如有 GPU)
distribution=$(. /etc/os-release;echo $ID$VERSION_ID)
curl -s -L https://nvidia.github.io/nvidia-docker/gpgkey | sudo apt-key add -
curl -s -L https://nvidia.github.io/nvidia-docker/$distribution/nvidia-docker.list | \
    sudo tee /etc/apt/sources.list.d/nvidia-docker.list
sudo apt-get update && sudo apt-get install -y nvidia-container-toolkit
sudo systemctl restart docker

# 5. 验证安装
docker --version
docker compose version
nvidia-smi  # 如有 GPU
```

### Day 1: 代码和配置

```bash
# 1. 克隆代码
git clone <repository-url>
cd <repository-name>

# 2. 配置环境
cp .env.example .env
# 编辑 .env 设置必要的值

# 3. 检查许可证
chmod +x scripts/*.sh
./scripts/bootstrap_models.sh --dry-run

# 4. 下载模型（可选，如需真实模型）
ALLOW_COMMERCIAL=true ./scripts/bootstrap_models.sh
```

### Day 2: 部署和测试

```bash
# 1. 运行本地测试
pip install -r requirements.txt
INLINE_SERVICES=true pytest -q

# 2. 构建 Docker 镜像
docker compose build

# 3. 启动服务
docker compose up -d

# 4. 等待服务就绪
python scripts/health_check.py --wait --timeout 120

# 5. 验证服务
curl http://localhost:8000/health
curl http://localhost:8501/_stcore/health

# 6. 访问 Streamlit UI
# 打开浏览器访问 http://<服务器IP>:8501
```

## 服务端口映射

| 服务 | 容器端口 | 主机端口 | 说明 |
|------|----------|----------|------|
| agent_core | 8000 | 8000 | 主 API 入口 |
| svc_ocr | 8081 | 8081 | OCR 服务 |
| svc_gene | 8082 | 8082 | 基因分析服务 |
| svc_medical | 8083 | 8083 | 医疗分析服务 |
| svc_intervention | 8084 | 8084 | 干预建议服务 |
| svc_dialogue | 8085 | 8085 | 对话生成服务 |
| streamlit | 8501 | 8501 | Web UI |

## 常见问题排查

### 服务无法启动

```bash
# 查看日志
docker compose logs -f <service_name>

# 检查容器状态
docker compose ps

# 重启服务
docker compose restart <service_name>
```

### 健康检查失败

```bash
# 运行健康检查脚本
python scripts/health_check.py -v

# 检查单个服务
curl http://localhost:8000/health
```

### 内存不足

```bash
# 检查内存使用
docker stats

# 减少并发或使用量化模型
# 编辑 .env 调整配置
```

## 验收标准

1. ✅ 所有服务健康检查通过
2. ✅ Streamlit UI 可访问
3. ✅ 示例数据可以成功处理
4. ✅ 日志正确写入 `logs/*.jsonl`
5. ✅ 结果正确保存到 `data/results/`
6. ✅ 免责声明正确显示

## 联系方式

如有问题，请参考：
- `docs/design.md` - 系统设计文档
- `docs/requirements.md` - 需求文档
- `docs/部署方案.md` - 详细部署方案
- `README.md` - 快速入门指南
