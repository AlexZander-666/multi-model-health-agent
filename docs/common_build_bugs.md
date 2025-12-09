# 新手构建常见 Bug 及解决方案

> 适用范围：`c:\Users\14774\Desktop\TEST2222` 代码仓库。内容结合当前代码实现（FastAPI + Pipelines + Docker Compose）整理，可直接在向 Mentor 汇报时引用。

## 1. `docker compose up` 提示找不到 `.env`
- **触发方式**：克隆仓库后直接 `docker compose up --build`，但没有先复制 `.env.example`。
- **错误表现**：Docker 报 `failed to load .env file: stat /workspace/.env: no such file or directory`，服务无法启动。
- **根因定位**：`docker-compose.yml:6-15` 中所有服务都通过 `env_file: - .env` 加载变量，文件缺失会导致 Compose 直接退出。
- **解决方案**：
  1. `cp .env.example .env`（Windows PowerShell 可用 `Copy-Item .env.example .env`）。
  2. 根据环境补全 `HUGGINGFACE_TOKEN`、`PII_SALT`、`INLINE_SERVICES` 等字段，参考 `.env.example` 注释。
  3. 再执行 `docker compose up --build`。

## 2. 本地跑 Agent Core 报 `httpx.ConnectError`
- **触发方式**：在未启动 5 个服务容器时，直接 `uvicorn agent_core.app:app --reload` 并保持 `.env` 中 `INLINE_SERVICES=false`。
- **错误表现**：调用 `POST /pipeline/run` 时终端抛出 `httpx.ConnectError: [Errno 111] Connect call failed ('svc_gene', 8082)`。
- **根因定位**：`agent_core/clients.py:16-57` 默认 `INLINE_SERVICES=False` 会把请求发到 `svc_*` URL，上线文没有容器就会连接失败。
- **解决方案**：
  - 纯 Python 调试：`INLINE_SERVICES=true uvicorn agent_core.app:app --reload`（或在 `.env` 设置）。
  - Docker 模式：保持 `INLINE_SERVICES=false` 但确保 `docker compose up` 已将 `svc_ocr..svc_dialogue` 启动。

## 3. `uvicorn agent_core.app:app` 报 `ModuleNotFoundError`
- **触发方式**：在 `agent_core/` 子目录内执行 `uvicorn app:app --reload`，未把仓库根目录加入 `PYTHONPATH`。
- **错误表现**：`ModuleNotFoundError: No module named 'agent_core'` 或 `No module named 'shared'`。
- **根因定位**：项目依赖包形式导入（`agent_core/app.py` 第 19 行起大量 `from agent_core...`），需要在仓库根路径运行或手动添加 `sys.path`（`tests/test_pipeline.py:7-12` 里用 `sys.path.append(str(ROOT))` 做了示范）。
- **解决方案**：
  1. 切回仓库根目录运行 `uvicorn agent_core.app:app --reload`。
  2. 或者在命令前添加 `PYTHONPATH=. uvicorn agent_core.app:app --reload`。

## 4. FastAPI 上传接口报 “Form data requires python-multipart”
- **触发方式**：只安装了部分依赖，未执行 `pip install -r requirements.txt` 就运行 API。
- **错误表现**：访问 `POST /pipeline/run` 或服务 `/ocr` 时报 `RuntimeError: Form data requires "python-multipart" to be installed`。
- **根因定位**：`agent_core/app.py:73-82` 使用了 `File(...)`/`Form(...)`，FastAPI 在解析 multipart 请求时必须加载 `python-multipart`（`requirements.txt:5` 已列出）。
- **解决方案**：
  - 重新安装依赖：`python -m pip install --upgrade pip && pip install -r requirements.txt`。
  - 若只缺单个包：`pip install python-multipart`。

## 5. `scripts/bootstrap_models.sh` 被许可证阻断
- **触发方式**：保持默认 `ALLOW_COMMERCIAL=false` 运行脚本，遇到 CADD/REVEL 等“非商业许可”模型。
- **错误表现**：脚本打印 `License gating failed for CADD (non-commercial use only)` 并以退出码 2 终止，`logs/model_audit.jsonl` 只写入部分条目。
- **根因定位**：`scripts/bootstrap_models.sh:232-263` 检查 `license_text`，一旦包含 *non-commercial* 且 `ALLOW_COMMERCIAL` 不为 true 就立即退出。
- **解决方案**：
  1. 先 `./scripts/bootstrap_models.sh --dry-run` 做记录。
  2. 评估许可后（内部测试场景）通过 `setx ALLOW_COMMERCIAL true` 或在命令前加 `ALLOW_COMMERCIAL=true ./scripts/bootstrap_models.sh`。
  3. 审核完成后附上 `logs/model_audit.jsonl` 结果供合规备案。

## 6. HuggingFace 模型下载报 401/403
- **触发方式**：下载 Meta LLaMA、Qwen3 等需要登录授权的模型，但未设置 `HUGGINGFACE_TOKEN` 或令牌权限不足。
- **错误表现**：`huggingface_hub.utils._validators.HFValidationError: 401 Client Error` 或 `403 Client Error`。
- **根因定位**：`scripts/bootstrap_models.sh:209-220` 对 `huggingface.co` URL 使用 `snapshot_download`，会读取 `HUGGINGFACE_TOKEN`。缺 token 就会被 HF 拒绝，日志中 `license_check` 仍为 ok 但下载失败。
- **解决方案**：
  - 在 HuggingFace 个人设置中创建读取 token。
  - 将 token 写入 `.env`（`HUGGINGFACE_TOKEN=hf_xxx`）或执行前 `setx HUGGINGFACE_TOKEN hf_xxx`。
  - 重新运行 `ALLOW_COMMERCIAL=true ./scripts/bootstrap_models.sh`，确认 `models/<slug>/.complete` 存在。

## 7. 下载脚本提示 “No downloader is available”
- **触发方式**：在裸 Windows PowerShell 环境执行模型脚本，没有安装 `aria2c`、`wget` 或 `curl`。
- **错误表现**：脚本输出 `No downloader (aria2c/wget/curl) is available.`，随后 `Download failed for ...`，模型目录为空。
- **根因定位**：`scripts/download_helpers.sh:8-34` 的 `download_with_resume` 必须找到其中一个命令，否则直接返回错误码 2。
- **解决方案**：
  1. 在 Windows 下安装 `aria2`（Winget：`winget install aria2.aria2`）或启用 Git Bash 自带 `curl`。
  2. 将安装目录加入 `PATH` 后重新运行脚本。
  3. 也可以在 WSL/容器里执行脚本，确保标准下载工具可用。

## 8. Streamlit 提示 “无法连接 Agent Core”
- **触发方式**：单独运行 `streamlit run streamlit_app/app.py`，但 Agent Core 没有在本机 `8000` 端口提供服务（例如只启动了 Docker 内部服务）。
- **错误表现**：侧边栏状态卡片显示 `❌ 无法连接 Agent Core: HTTPConnectionPool(host='localhost', port=8000)`，表单无法提交。
- **根因定位**：`streamlit_app/app.py:13-18` 默认 `API_BASE = os.environ.get("AGENT_CORE_URL", "http://localhost:8000")`。如果 Streamlit 运行在宿主机而 Agent Core 在容器里，只暴露了容器网络，则默认地址不可用。
- **解决方案**：
  - Docker Compose 下运行 Streamlit：保持 `.env` 中 `AGENT_CORE_URL=http://agent_core:8000`，并使用 `docker compose up`.
  - 仅本地跑 FastAPI：确保 `uvicorn agent_core.app:app --port 8000` 正在运行，或把环境变量改为 `AGENT_CORE_URL=http://127.0.0.1:8000`。
  - 若 Agent Core 暴露在自定义端口，修改 `.env`、重新 `streamlit run`。

## 9. PowerShell 无法执行 `source .venv/bin/activate`
- **触发方式**：照搬 `README.md` “Quick Start” 中的 Bash 命令，在 Windows PowerShell 或 CMD 中直接输入 `source .venv/bin/activate`。
- **错误表现**：终端显示 `'source' 不是内部或外部命令` 或 PowerShell 报 “.venv\Scripts\Activate.ps1 无法加载，因为在此系统上禁止运行脚本”。
- **根因定位**：README 示例默认 Bash 环境；而 Windows 虚拟环境入口在 `.venv\Scripts\Activate.ps1`（PowerShell）或 `activate.bat`（CMD），需要不同命令。
- **解决方案**：
  1. 使用 PowerShell：运行 `.\.venv\Scripts\Activate.ps1`（若提示执行策略限制，先执行 `Set-ExecutionPolicy -Scope Process Bypass`）。
  2. CMD：运行 `.\.venv\Scripts\activate.bat`。
  3. WSL/Git Bash：可继续 `source .venv/bin/activate`。

## 10. Windows 环境提示 “'./scripts/bootstrap_models.sh' 不是内部命令”
- **触发方式**：在 Windows CMD/PowerShell 中直接执行 `./scripts/bootstrap_models.sh`。
- **错误表现**：终端提示 `'./scripts/bootstrap_models.sh' 不是内部或外部命令`，或 `bash` 命令不存在。
- **根因定位**：所有 *.sh 都假设 GNU Bash（脚本第一行 `#!/usr/bin/env bash`），而默认 Windows shell 不支持；README 也在“Bootstrap models”中默认 *nix。
- **解决方案**：
  - 使用 Git Bash、WSL 或 Docker 容器执行脚本。
  - 或者在 Windows 上通过 `bash scripts/bootstrap_models.sh`（依赖 Git Bash）运行。

## 11. 运行脚本报 `Permission denied`
- **触发方式**：在 Linux/Mac 上从 ZIP 拷贝本仓库，脚本未保留可执行权限就直接 `./scripts/*.sh`。
- **错误表现**：Shell 提示 `permission denied: ./scripts/bootstrap_models.sh`。
- **根因定位**：脚本默认需要可执行位；`README.md:37` 推荐 `chmod +x scripts/*.sh`，若跳过会导致 OS 不允许执行。
- **解决方案**：在仓库根目录运行 `chmod +x scripts/*.sh` 或针对单个脚本设置权限，再重新执行。

## 12. 缺少 `huggingface_hub` 导致模型下载失败
- **触发方式**：未执行 `pip install -r requirements.txt`，直接运行 `scripts/bootstrap_models.sh` 触发 HuggingFace 下载。
- **错误表现**：脚本在 `hf_hub` 分支打印 `huggingface_hub is required for hf downloads` 后退出。
- **根因定位**：`scripts/bootstrap_models.sh:177` 的 Python 片段需要 `huggingface_hub` 包；依赖见 `requirements.txt:7`。
- **解决方案**：先 `pip install -r requirements.txt`（或至少 `pip install huggingface_hub`），再运行脚本。

## 13. `pytest -q` 连接 svc_* 端口失败
- **触发方式**：在 shell 中显式设置 `INLINE_SERVICES=false`（例如 `.env` 里保留 Docker 配置），随后运行 `pytest -q`。
- **错误表现**：`tests/test_pipeline.py` 在 `client.post("/pipeline/run")` 时抛出 `httpx.ConnectError`，因为它尝试访问 `svc_gene:8082`。
- **根因定位**：测试文件只用 `os.environ.setdefault("INLINE_SERVICES", "true")`（`tests/test_pipeline.py:9-12`），若外部已设置为 `false` 则保持分布式模式而测试并未启动服务容器。
- **解决方案**：
  - 在运行测试前 `set INLINE_SERVICES=true`（PowerShell 用 `$env:INLINE_SERVICES="true"`）。
  - 或者清理 `.env` 里的 `INLINE_SERVICES=false` 并重新打开终端。

## 14. 运行 FastAPI 报 `ModuleNotFoundError: fastapi`
- **触发方式**：跳过依赖安装直接执行 `uvicorn agent_core.app:app --reload`。
- **错误表现**：Python 报 `ModuleNotFoundError: No module named 'fastapi'` / `httpx` / `pydantic` 等。
- **根因定位**：项目完全依赖 `requirements.txt` 中的包（FastAPI、httpx、pydantic 等）；未安装任何依赖就运行。
- **解决方案**：在虚拟环境中执行 `pip install -r requirements.txt`，如遇网络问题按公司镜像配置 `PIP_INDEX_URL`。

## 15. Docker 暴露端口冲突
- **触发方式**：本地已有服务占用 8000/8081-8085/8501 端口，再执行 `docker compose up`.
- **错误表现**：Docker 报 `Bind for 0.0.0.0:8000 failed: port is already allocated`，对应容器无法启动。
- **根因定位**：`docker-compose.yml` 明确把容器端口映射为宿主同名端口（如 `svc_gene` 使用 `8082:8082`），端口冲突即失败。
- **解决方案**：
  1. 使用 `netstat -ano`/`lsof -i` 查出占用程序并结束。
  2. 或修改 `docker-compose.yml` 的 `ports`，例如将 Agent Core 暴露为 `18000:8000`，然后更新 Streamlit `.env` 的 `AGENT_CORE_URL`。

## 16. `docker compose` 提示无法连接 daemon
- **触发方式**：未启动 Docker Desktop（Windows/Mac）或 Linux 上当前用户不在 `docker` 组。
- **错误表现**：执行任意 `docker compose` 命令返回 `Cannot connect to the Docker daemon at unix:///var/run/docker.sock`.
- **根因定位**：部署依赖 Docker 引擎；daemon 未运行或无权限导致 CLI 失败。
- **解决方案**：
  - 在 Windows/Mac 先打开 Docker Desktop；Linux 执行 `sudo systemctl start docker` 并 `sudo usermod -aG docker $USER` 后重新登录。

## 17. `python scripts/health_check.py` 报 `ModuleNotFoundError: requests`
- **触发方式**：未安装依赖情况下执行 `python scripts/health_check.py --wait`。
- **错误表现**：脚本启动即抛 `ModuleNotFoundError: No module named 'requests'`。
- **根因定位**：脚本顶部 `import requests`（`scripts/health_check.py:14`）；`requirements.txt` 已包含 `requests`，但需要先安装。
- **解决方案**：执行 `pip install -r requirements.txt` 或单独 `pip install requests`。

## 18. `scripts/replay.py` 提示找不到 job
- **触发方式**：随意输入 `python scripts/replay.py <job_id>`，但 `data/raw/<job_id>` 目录不存在。
- **错误表现**：脚本 `SystemExit: Job <job_id> not found under ...`（`scripts/replay.py:28-31`）。
- **根因定位**：重放脚本只支持已有的缓存 job；目录结构由 Agent Core 运行后生成。
- **解决方案**：
  1. 先运行一次 `POST /pipeline/run`（或 Streamlit 示例）获取真实 `job_id`。
  2. 到 `data/raw/` 核对目录存在，再执行 `python scripts/replay.py <job_id>`。

## 19. 上传空 VCF 返回 400
- **触发方式**：上传了 0 字节的 VCF（例如直接创建了空文件）。
- **错误表现**：Agent Core 返回 `HTTP 400 {"detail": "VCF 文件为空"}`。
- **根因定位**：`agent_core/app.py:206` 在读取上传文件后校验长度，小于等于 0 即抛 `HTTPException`。
- **解决方案**：确保 VCF 文件实际包含内容；如果通过脚本上传，确认 `files={"vcf_file": ("*.vcf", open(...,"rb"), "text/plain")}` 写入真实字节。

## 20. 缺少 `vcf_file` 字段导致 422
- **触发方式**：调用 `/pipeline/run` 时只上传报告或 notes，没有 `vcf_file`。
- **错误表现**：FastAPI 自动返回 `422 Unprocessable Entity`，提示 `vcf_file` 是必填字段。
- **根因定位**：接口签名 `vcf_file: UploadFile = File(...)`（`agent_core/app.py:74`）强制必填。
- **解决方案**：在所有调用（Streamlit、自写脚本、Postman）中都提供合法 VCF；如果仅测试 UI，可勾选“使用示例数据”。

## 21. Windows 路径只读导致写入失败
- **触发方式**：把仓库存放在 OneDrive/Program Files 等只读路径，运行 API 时需要写 `data/raw`/`data/results`。
- **错误表现**：日志中抛出 `PermissionError: [Errno 13] Permission denied: 'data\\raw\\<job_id>'`。
- **根因定位**：`services/common.py:7-21` 会对 `data/raw`、`data/results` 创建/写入；路径需具备写权限。
- **解决方案**：将仓库移动到用户目录（如 `C:\Users\<you>\Projects`）或调整文件夹权限，再重新运行。

## 22. `pytest` 报找不到示例文件
- **触发方式**：使用 Git 的 sparse checkout 或者只复制了部分目录，缺少 `demo/samples`。
- **错误表现**：`tests/test_pipeline.py` 读取样本时报 `FileNotFoundError: [Errno 2] No such file or directory: 'demo/samples/sample_vcf_1.vcf'`。
- **根因定位**：测试依赖 `demo/samples` 下的 3 个文件（`tests/test_pipeline.py:15-24`）。
- **解决方案**：确保完整克隆仓库，或从主仓复制 `demo/samples/*.vcf|*.txt`；必要时执行 `git sparse-checkout add demo/samples`。

## 23. `docker: 'compose' is not a docker command`
- **触发方式**：安装的还是旧版 `docker-compose`（V1），未升级 Docker CLI 插件。
- **错误表现**：执行 `docker compose up` 时提示 `docker: 'compose' is not a docker command`.
- **根因定位**：项目 README/脚本全部使用新语法 `docker compose`；旧版本需要单独安装插件。
- **解决方案**：升级 Docker Desktop 或在 Linux 运行 `sudo apt-get install docker-compose-plugin`；升级后 `docker compose version` 应可输出信息。

## 24. Windows `pip install -r requirements.txt` 构建 `httptools` 失败
- **触发方式**：在未安装 VS Build Tools 的 Windows 环境执行 `pip install -r requirements.txt`（其中含 `uvicorn[standard]`）。
- **错误表现**：`pip` 在安装 `httptools`/`uvloop` 时提示 `error: Microsoft Visual C++ 14.0 or greater is required`.
- **根因定位**：`uvicorn[standard]` 会拉取 `httptools`、`uvloop` 等需要 C 编译器；Windows 无预编译 wheel 时需本地编译。
- **解决方案**：
  - 优先在 WSL/Linux 容器里安装，或
  - 安装 `Microsoft C++ Build Tools`，或
  - 临时改用 `pip install uvicorn`（不带 `[standard]`）再补装 `pip install watchfiles websockets`.

## 25. `/usr/bin/env: 'bash\r': No such file or directory`
- **触发方式**：在 Windows 上启用 `git config core.autocrlf=true`，导致脚本被写成 CRLF；Linux/WSL 执行脚本时报错。
- **错误表现**：运行 `./scripts/deploy_tencent.sh`（或任何 .sh）显示 `/usr/bin/env: ‘bash\r’: No such file or directory`。
- **根因定位**：行尾 `\r\n` 会被解释为 `bash\r`；必须使用 LF。
- **解决方案**：运行 `git config core.autocrlf input` 后重新克隆，或针对脚本执行 `dos2unix scripts/*.sh`。

## 26. `python3` 命令不存在导致脚本失败
- **触发方式**：在 Windows PowerShell 里运行 `./scripts/bootstrap_models.sh`，系统只有 `python`/`py` 命令。
- **错误表现**：脚本在执行嵌入式 `python3 - <<'PY'` 段时提示 `python3: command not found`。
- **根因定位**：脚本内多次直接调用 `python3`（例如 `process_download`、CSV 解析）。默认 Windows 安装不会创建 `python3` 别名。
- **解决方案**：
  1. 在 Microsoft Store 安装 Python 时勾选 “Add python.exe to PATH” 并创建 `python3` 符号链接，或
  2. 手动运行 `py`/`python` 重命名：`doskey python3=py $*`，或
  3. 直接在 WSL/Git Bash（自带 `python3`）执行脚本。

## 27. Streamlit 示例模式报 “示例文件不存在”
- **触发方式**：删除 `demo/samples` 或者将仓库浅拷贝到不含样本的目录后，在 Streamlit 中勾选“使用示例数据”。
- **错误表现**：UI 弹出 `st.error("示例 VCF 文件不存在: ...")`（`streamlit_app/app.py:120-130`），任务无法提交。
- **根因定位**：Streamlit 直接读取 `demo/samples/sample_vcf_1.vcf`、`sample_report_1.txt`、`sample_report_2.txt`；缺文件就终止。
- **解决方案**：恢复 `demo/samples` 目录或复制原始样本文件，确保三份文件存在。

## 28. VCF 使用 gzip/txt 以外编码导致 `UnicodeDecodeError`
- **触发方式**：上传 `.vcf.gz` 或非 UTF-8 编码的 VCF。
- **错误表现**：Gene 服务日志出现 `UnicodeDecodeError: 'utf-8' codec can't decode byte...`，流程失败。
- **根因定位**：`pipelines/gene.py:35-41` 直接 `vcf_path.open(encoding="utf-8")`，未处理压缩/其他编码。
- **解决方案**：
  - 在上传前解压 `.vcf.gz` 并转换为 UTF-8。
  - 或为自定义脚本补充 `vcf_path.read_bytes().decode('gbk', errors='ignore')` 后再写回 UTF-8。

## 29. OCR 上传图片/PDF 仅得到 “[binary:*.pdf] ...`”
- **触发方式**：把 PDF/JPG 上传到 `/ocr`。
- **错误表现**：返回的 `markdown` 是 `[binary:.pdf] <hex>` 而不是文本，后续 Medical 输出“未检测到结构化指标”。
- **根因定位**：`pipelines/ocr.py:8-28` 只是尝试按文本读取，失败后只截取前 128 字节；当前版本还未集成真实 OCR 引擎。
- **解决方案**：
  - 在 MVP 阶段，可先把 PDF 转为 `.txt` 上传，或
  - 按 `docs/requirements.md` 指引接入 dots.ocr/PaddleOCR 并更新 `run_ocr`。

## 30. 企业代理阻断 Docker 构建导致 `apt-get update` 失败
- **触发方式**：在未配置代理的企业网络中运行 `docker compose build`，容器内 `apt-get update` 无法访问外网。
- **错误表现**：构建阶段卡在 `apt-get update` 并报 `Temporary failure resolving 'deb.debian.org'`。
- **根因定位**：`Dockerfile:9-22` 需要访问 Debian/pyPI 源，企业网络需自定义代理。
- **解决方案**：
  - 在构建命令中加代理：`docker build --build-arg http_proxy=... --build-arg https_proxy=...`.
  - 或在公司提供的离线源中配置 `sources.list`，再构建。

-## 31. `/ready` 显示 `not_ready` 或 `ConnectError`
- **触发方式**：仅启动 Agent Core（或 inline uvicorn），`.env` 中 `INLINE_SERVICES=false`，未启动 `svc_*` 容器。
- **错误表现**：访问 `GET /ready` 抛出 `httpx.ConnectError` 或响应 `"status": "not_ready"`，日志显示某个 svc_* 无法连接。
- **根因定位**：`agent_core/app.py:148-169` 里 `ready()` 在分布式模式下轮询 `SERVICE_URLS`，如果 `INLINE_SERVICES` 仍为 `false`，则会尝试访问 `svc_*` 主机；没有容器时就报错。
- **解决方案**：
-  1. 本地调试时将 `INLINE_SERVICES=true`（或在 `.env` 里设置）再启动 `uvicorn agent_core.app:app --reload --host 0.0.0.0`。
-  2. 如果必须跑分布式模式，先通过 `docker compose up --build` 启动五个服务。
-  3. 在 readiness 脚本中，先确认 `INLINE_SERVICES` 逻辑后再调用 `GET /ready`。

## 32. `.env` 修改无效直到重启容器
- **触发方式**：编辑 `.env` 中的任意变量（如 `INLINE_SERVICES`、`AGENT_CORE_URL`）后直接再运行 `docker compose up`。
- **错误表现**：Compose 继续使用旧配置（日志仍显示老值），修改没有生效。
- **根因定位**：Docker Compose 在启动容器时只读取一次 `.env`，如果容器一直在运行，环境变量不会热加载。
- **解决方案**：
-  1. `docker compose down` 清理旧容器，再执行 `docker compose up --build`。
-  2. 对于 Streamlit/uvicorn 这类本地进程，重启命令行会重新加载 `.env`。
-  3. 习惯用 `docker compose restart` 或 `down` + `up` 来确保新变量上墙。

## 33. 从 `streamlit_app/` 子目录直接运行 Streamlit 触发 `ModuleNotFoundError`
- **触发方式**：进入 `streamlit_app/` 后执行 `streamlit run app.py`，未把仓库根目录加入 `PYTHONPATH`。
- **错误表现**：报 `ModuleNotFoundError: No module named 'shared'` 或 `services` 等内部模块无法导入。
- **根因定位**：Streamlit 只从当前工作目录解析模块，`shared` 在仓库根目录。其他脚本（如 `tests/test_pipeline.py`）通过 `sys.path.append(str(ROOT))` 规避。
- **解决方案**：
-  1. 总是在仓库根目录执行 `streamlit run streamlit_app/app.py`。
-  2. 或在命令前加 `PYTHONPATH=. streamlit run streamlit_app/app.py`。
-  3. 在 PowerShell/CMD 中先 `cd c:\...\TEST2222` 再跑 Streamlit。

## 34. Docker Compose 里 Streamlit 访问 Agent Core 报 `Connection refused`
- **触发方式**：`docker compose up` 后 Streamlit 容器仍使用 `.env` 默认 `AGENT_CORE_URL=http://localhost:8000`。
- **错误表现**：Streamlit UI 显示 `❌ 无法连接 Agent Core: HTTPConnectionPool(host='localhost', port=8000)`；`docker compose logs streamlit` 也报错。
- **根因定位**：容器内的 `localhost` 指向 Streamlit 容器自身，应使用 Compose 服务名 `agent_core`；`.env.example` 里默认值适合宿主机但不适合 Compose 网络。
- **解决方案**：
-  1. 在 `.env` 中把 `AGENT_CORE_URL=http://agent_core:8000`，或在 `docker-compose.yml` 里通过 `environment` 覆盖。
-  2. 如果要从宿主访问 Agent Core（非容器内），保持 `AGENT_CORE_URL=http://localhost:8000` 并确保 `ports` 映射正确。
-  3. 每次修改 `.env` 后再 `docker compose down && up`。

## 35. Agent Core 仅监听 `127.0.0.1` 导致其他容器连接失败
- **触发方式**：直接 `uvicorn agent_core.app:app --reload`（未加 `--host 0.0.0.0`）并从 `streamlit` 或 `svc_*` 调用。
- **错误表现**：服务端仍然启动，但其他容器调用 `POST /pipeline/run` 会报 `ConnectionRefusedError`。
- **根因定位**：`uvicorn` 默认监听本地回环地址，不能被 `docker compose` 网络外部访问；Dockerfile/Compose 启动命令已经加了 `--host 0.0.0.0`，但本地调试如果忘记就会出问题。
- **解决方案**：
-  1. 开发时使用 `uvicorn agent_core.app:app --host 0.0.0.0 --reload`。
-  2. 将 `.env` 中的 `INLINE_SERVICES` 设置为 `true` 并在同一命令里加 `PYTHONPATH=. uvicorn ...`。
-  3. `docker-compose` 环境下无需额外操作，除非手动启动 Agent Core。

## 36. `SERVICE_TIMEOUT_SECONDS` 太短导致 `httpx.ReadTimeout`
- **触发方式**：在 `.env` 中使用默认 `120`，但同时设置 `GENE_MODE=genos`（API/本地都可能慢）或处理大型 VCF。
- **错误表现**：Agent Core 抛出 `httpx.ReadTimeout`，`logs/run_summary` 中某个组件标记 `failed`。
- **根因定位**：`agent_core/clients.py:16-57` 每次跨服务 HTTP 请求都使用 `HTTP_TIMEOUT`，默认 120 秒不足以等待 Genos API 本地加载或下载依赖。
- **解决方案**：
-  1. 在 `.env` 把 `SERVICE_TIMEOUT_SECONDS=300`（或更高）扩展超时时间。
-  2. 若仍然超时，可在日志中看具体是 OCR/Gene 还是 Dialogue，定位资源瓶颈。
-  3. 对于 Genos 本地，先预热模型（一次加载）以避免每次都重启。

## 37. 自定义 pipeline 输出但忘记更新 `shared/schemas` 触发验证错误
- **触发方式**：开发者对 `pipelines/*.py` 添加字段（例如 `GeneAnalysisOutput` 加 `confidence_map`）后直接调用 `docker compose up`。
- **错误表现**：某个服务返回数据时，调用方（Agent Core 或 HTTP 客户端）报 `pydantic_core.ValidationError: extra fields not permitted` 或 Streamlit 显示 422。
- **根因定位**：FastAPI + Pydantic 通过 `shared/schemas.py` 统一定义接口；未同步 `schemas` 导致服务/Agent Core 期待的结构不一致。
- **解决方案**：
-  1. 在 `shared/schemas.py` 新增字段并设置默认值。
-  2. 更新 `.env.example`、README 中的 API 样例与 Streamlit 表单。
-  3. 重新运行 `pytest -q` 以确保 `tests/test_pipeline.py` 仍然通过。

## 38. PowerShell 中 `set INLINE_SERVICES=true` 但任务还是 `false`
- **触发方式**：在 PowerShell 先执行 `$env:INLINE_SERVICES="true"`，打开另一个终端或重新开启 VS Code 后再运行 `pytest`。
- **错误表现**：新终端仍然看到 `INLINE_SERVICES=false`，`tests/test_pipeline.py` 或 `uvicorn` 继续向 `svc_*` 发请求。
- **根因定位**：PowerShell 的 `$env:` 变量仅在当前会话中有效，关闭或新建窗口后需要重新设置。
- **解决方案**：
-  1. 将变量写入 `.env` 并重启终端，或
-  2. 用 `setx INLINE_SERVICES true` 设置系统环境（重新登录生效），或
-  3. 每次打开终端后都运行 `$env:INLINE_SERVICES="true"` 再执行命令。

## 39. Apple Silicon (M1/M2) 上构建 Docker 报 `exec format error`
- **触发方式**：在 Mac M1 上直接 `docker compose up --build`。
- **错误表现**：日志在构建阶段抛 `standard_init_linux.go:211: exec user process caused: exec format error`，容器无法启动；或者 `pip install` 过程中提示 `illegal instruction: 4`。
- **根因定位**：基础镜像 `python:3.11-slim` 默认 x86_64，M1 机器需使用 `linux/amd64` 模式构建。
- **解决方案**：
-  1. 在 `docker-compose.yml` 对所有服务增加 `platform: linux/amd64`。
-  2. 或者使用 `docker buildx build --platform linux/amd64 --load` 先构建再 `docker compose`.
-  3. 本地调试可在 Intel 虚拟机或 GitHub Actions 上完成。

## 40. 企业代理/防火墙导致 `pip install -r requirements.txt` 失败
- **触发方式**：在有代理限制的网络下运行依赖安装命令，⽽未配置 `HTTPS_PROXY`/`PIP_INDEX_URL`。
- **错误表现**：`pip` 报 `Connection error`、`SSLError` 或 `Could not fetch URL https://pypi.org/simple/...`.
- **根因定位**：Python 默认直接访问 `pypi.org`，公司网络必须走代理或内部镜像。
- **解决方案**：
-  1. 设置环境变量：`$env:HTTPS_PROXY="http://proxy:3128"`（PowerShell）或 `export https_proxy=...`。
-  2. 修改 `pip` 配置：`pip config set global.index-url https://internal-mirror/simple`。
-  3. 在 `docker compose` 构建/`pip install` 前导入这些变量，使容器也能访问。

## 41. Windows 上 `pip install -r requirements.txt` 会尝试编译 `torch`/`transformers` 失败
- **触发方式**：在 Windows 未安装 CUDA/Build Tools 的干净环境运行依赖安装。
- **错误表现**：`pip` 卡在 `Building wheel for torch` 或提示 `error: Microsoft Visual C++ 14.0 or greater is required`。
- **根因定位**：`torch`/`transformers` 需要 C++ 编译器或预编译 wheel，默认 `pip` 可能尝试源码构建。
- **解决方案**：
-  1. 安装官方轮子：`pip install --index-url https://download.pytorch.org/whl/cpu torch`。
-  2. 或先安装 `Microsoft C++ Build Tools`（PowerShell 里用 `choco install visualcpp-build-tools`）。
-  3. 也可以在 WSL2/容器中构建 `torch`，再把产物拷贝到 Windows 环境。

## 42. OCR/Gene/Medical 等 `SERVICE_URL` 包含错误地址造成 `InvalidURL`
- **触发方式**：在 `.env` 中手动填 `OCR_SERVICE_URL=svc_ocr:8081`（缺少协议）或 `GENE_SERVICE_URL=http://127.0.0.1:8082` 但 Compose 网络使用 `agent_core`。
- **错误表现**：Agent Core 日志 `httpx.InvalidURL: Invalid URL 'svc_ocr:8081/ocr'`，或者 `Connection refused`。
- **根因定位**：`agent_core/clients.py` 直接用 `httpx.AsyncClient` 发请求，需要完整 `http://` 前缀和在容器中可达的 host。
- **解决方案**：
-  1. 确保 `.env` 中配置像 `OCR_SERVICE_URL=http://svc_ocr:8081`。
-  2. 对于本地调试可以指向 `http://localhost:8081` 并暴露相应端口；在 Compose 中推荐用服务名。
-  3. 修改 `docker compose` 的 `extra_hosts` 或 `network` 让自定义 host 可达。

## 43. INLINE 模式下旧容器端口占用让 `docker compose up` 失败
- **触发方式**：在 `.env` 设置 `INLINE_SERVICES=true` 后仍然运行 `docker compose up`，旧的 `svc_*` 容器还是存在，端口 8081-8085 已占用。
- **错误表现**：`docker` 报 `Bind for 0.0.0.0:8081 failed: port is already allocated`。
- **根因定位**：Compose 会同时启动所有服务，切换到 inline 也需要手动下线之前启动的 `svc_*`。
- **解决方案**：
-  1. 先执行 `docker compose down` 彻底停止旧服务。
-  2. 或者只启动需要的服务：`docker compose up agent_core streamlit`。
-  3. 若一定要同时运行 inline + containers，改用不冲突的端口（例如 `8081 -> 18081`）。

## 44. `.env` 改名未被 Compose 识别导致默认值生效
- **触发方式**：为了区分环境把 `.env` 改名为 `.env.local`，但没有在 `docker compose` 命令中指定新的 env 文件。
- **错误表现**：容器启动后仍然使用 `.env.example` 的默认值，缺少实际配置（如 `HUGGINGFACE_TOKEN`、`OCR_ENGINE`）。
- **根因定位**：Docker Compose 只会自动读取 `.env`，其它文件必须使用 `--env-file` 指定。
- **解决方案**：
-  1. 继续复制 `.env.example` 为 `.env` 并修改。
-  2. 如果想用 `.env.local`，启动时候加 `docker compose --env-file .env.local up --build`。
-  3. 也可在 Compose 文件里用 `env_file: .env.local` 使其永久生效。

## 45. `.env` 文件含 BOM/CRLF 导致部分变量读不到
- **触发方式**：在 Windows 下用某些编辑器保存 `.env`，文件带 BOM 或 `\r\n`，其中最后一行（如 `HUGGINGFACE_TOKEN=`）读出来是空字符串。
- **错误表现**：一些变量似乎“清空了”或 `docker compose` 报 `Invalid character '﻿'`。
- **根因定位**：`python-dotenv`/`os.environ` 读取时会把 BOM 当作字符，部分解析器对 `\r` 敏感。
- **解决方案**：
-  1. 使用 `Notepad++`、`VS Code` 另存为 `UTF-8 (without BOM)`。
-  2. VS Code 右下角点击 `CRLF` 改为 `LF`。
-  3. 重新执行 `docker compose down && up` 或重新运行 Python 进程。

## 46. Windows Defender/杀软锁定 `logs/*.jsonl` 导致 `PermissionError`
- **触发方式**：长时间运行测试或服务时，Windows Defender 会扫描刚刚写入的 `logs/run_summary.jsonl`，服务尝试追加时抛出 `PermissionError: [Errno 13]`.
- **错误表现**：`Agent Core`、`services/*` 的日志中反复出现 `Permission denied`，pipeline 返回 500。
- **根因定位**：`shared/logs.py` 每次调用 `append_jsonl` 都直接打开文件，若文件被其他进程短暂锁定就写不进去。
- **解决方案**：
-  1. 给 `docs`, `logs`, `data` 文件夹加 Windows Defender 排除。
-  2. 或用 `PowerShell` 以管理员身份运行 `docker compose`/`pytest`。
-  3. 避免同时打开大量 `.jsonl`（例如不要用文本编辑器实时锁定它们）。

## 47. `python scripts/replay.py <job_id>` 报找不到 job 的时候刚清理 `data/raw`
- **触发方式**：开发结束后执行 `git clean -fdx` 或手动删除 `data/raw` 目录。
- **错误表现**：重放脚本抛 `SystemExit: Job <job_id> not found under data/raw`.
- **根因定位**：`scripts/replay.py` 仅能重演已存在在 `data/raw/<job_id>` 的上传文件；清理后原始 VCF 和报告就没了。
- **解决方案**：
-  1. 保留需要复现的 `data/raw/<job_id>` 目录，不要清理。
-  2. 若已删除，重新 POST `/pipeline/run` 生成新的 job 并引用新的 job_id。
-  3. 可借助 `logs/run_summary.jsonl` 查找最近 job_id。

## 48. `docker compose up` 资源占用超标触发 OOM/Kill
- **触发方式**：在资源有限的笔记本（例如 8G 内存）直接 `docker compose up --build`。
- **错误表现**：`docker` 报 `OOM killed`，某个服务不停重启；`docker stats` 显示内存饱和。
- **根因定位**：五个服务 + Streamlit + Agent Core 都启动，占用较多，某些容器（如 Dialogue/Genos local）还可能加载大型模型。
- **解决方案**：
-  1. 用 `docker compose up agent_core streamlit` 只跑核心服务。
-  2. 为每个容器在 `docker-compose.yml` 中添加 `deploy.resources.limits.memory: 1g`（注意 Compose V2 需引入 `Compose specification`）或在 Docker Desktop 里限制总体内存。
-  3. 关闭 Genos local 模式，只用 cloud API，减少占用。

## 49. `.env.example` 里增加新变量但 `docs`/README 未同步导致用户未配置
- **触发方式**：更新仓库（或 `README`）后新增 `SERVICE_TIMEOUT_SECONDS`、`REFRESH_KEY` 等但没同步 docs。
- **错误表现**：用户复制 `.env.example` 初始化 `.env`，但某些必要字段未填，运行时报 `KeyError` 或日志缺少上下文。
- **根因定位**：文档和 `.env.example` 需要同步，否则新字段会被遗漏；用户看到的 README 与实际代码不一致。
- **解决方案**：
-  1. 每次新增 env 变量同时更新 `.env.example`、`README.md`、`streamlit_app` 里的配置输入。
-  2. 在 `docs/common_build_bugs.md` 里记录这种约定，保持手动补充 checklist。
-  3. 发布 PR 时注明新增的 env 名称和用途（例如 `INLINE_SERVICES`, `AGENT_CORE_URL`）。

## 50. 更改 Agent Core 端口后忘记更新 `AGENT_CORE_URL`
- **触发方式**：在 `docker-compose.yml` 里把 `agent_core` 的 `ports` 改为 `18000:8000`（或 `uvicorn --port 9000`），但 `.env` 里的 `AGENT_CORE_URL` 仍是 `http://localhost:8000`。
- **错误表现**：Streamlit 提交任务会报 `Connection refused`；`tests/test_pipeline.py` 也无法连接到 8000 端口。
- **根因定位**：Streamlit、测试套件、其他脚本都通过 `AGENT_CORE_URL` 指向 Agent Core；端口不一致会导致 404/拒绝。
- **解决方案**：
-  1. 把 `.env` 中 `AGENT_CORE_URL=http://localhost:18000`（或你实际绑定的端口）。
-  2. 如果 Codec CLI 也使用 `AGENT_CORE_URL`，记得同步 `streamlit_app` 的环境变量。
-  3. 重新启动所有涉及的服务以应用新的端口配置。

## 51. 开启 Genos 但是忘记设置 `GENE_MODE=genos`
- **触发方式**：希望使用 Genos-1.2B，结果只在 `.env` 修改 `GENOS_MODE`，但没把 `GENE_MODE` 设为 `genos`。
- **错误表现**：`logs/gene.jsonl` 仍显示 `model_stack` 为 `EVEscape,CADD,BioMedLM`，Streamlit UI 不会展示 Genos 输出。
- **根因定位**：`services/gene.py` 只有在 `GENE_MODE=="genos"` 时才会调用 `run_gene_genos`；其他情况走默认逻辑。
- **解决方案**：
-  1. 在 `.env` 里把 `GENE_MODE=genos`。
-  2. 选择 `GENOS_MODE=api` 或 `local`（默认为 `api`），按需下载/配置模型。
-  3. 重启 Agent Core/`svc_gene` 容器以应用新模式。

## 52. Genos API 模式缺少 `GENOS_API_TOKEN`
- **触发方式**：设置 `GENE_MODE=genos`、`GENOS_MODE=api`，但 `.env` 没写 `GENOS_API_TOKEN`。
- **错误表现**：`services/gene` 或 Agent Core 返回 `ValueError: GENOS_API_TOKEN environment variable not set`。
- **根因定位**：`pipelines/gene_genos.py` 里 `_run_genos_api` 立即检查 `GENOS_API_TOKEN`。
- **解决方案**：
-  1. 从 Genos 提供方获取 Token 并写入 `.env`。
-  2. 不要把 Token 提交到 git，可借助 `.env` 或 CI secrets。
-  3. 重启服务以让环境变量生效。

## 53. API 模式报 `genos-client not installed`
- **触发方式**：跳过依赖安装或使用精简 `requirements`，`genos-client` 未被安装。
- **错误表现**：`RuntimeError: genos-client not installed. Run: pip install genos-client`。
- **根因定位**：`pipelines/gene_genos.py` 里 `_run_genos_api` 依赖 `genos.create_client`。
- **解决方案**：
-  1. `pip install -r requirements.txt` 保证安装 `genos-client>=0.1.0`。
-  2. Docker 镜像里确认 `pip install` 没被缓存，必要时 `docker compose build --no-cache`。
-  3. 用 `pip show genos-client` 检查版本。

## 54. 本地 Genos 报 `transformers and torch required for local mode`
- **触发方式**：`GENOS_MODE=local` 但只安装了基础依赖。
- **错误表现**：500 错誤伴随 `RuntimeError: transformers and torch required for local mode`。
- **根因定位**：`_run_genos_local` 首先导入 `torch`/`transformers`，缺少会立刻抛出。
- **解决方案**：
-  1. 运行 `pip install -r requirements.txt`，该文件已包含 `torch`、`transformers`。
-  2. 缓存 wheel 或使用 `pip download` 先离线包，再 `pip install --no-index`。
-  3. 重新构建 Docker/服务以将依赖注入环境。

## 55. `GENOS_MODEL_PATH` 指向的模型缺失
- **触发方式**：本地模式下把 `.env` 设为 `models/Genos-1.2B` 但目录为空或不存在。
- **错误表现**：`AutoModel.from_pretrained` 报 `OSError` 找不到 `config.json` 或 `pytorch_model.bin`。
- **根因定位**：`pipelines/gene_genos.py` 先检查 `_run_genos_local._model`，路径必须包含完整 HF 检出。
- **解决方案**：
-  1. 将模型下载到 `models/Genos-1.2B`（例如用 `scripts/bootstrap_models.sh` 或 Hugging Face CLI）。
-  2. 确保目录下有 `config.json`、`tokenizer.json`、`pytorch_model.bin`。
-  3. 如果走主机其他位置，更新 `.env` 中 `GENOS_MODEL_PATH` 并重启服务。

## 56. 本地 Genos 自动选 GPU 但机器只有 CPU
- **触发方式**：在无 GPU 的机器上启用 `GENOS_MODE=local`。
- **错误表现**：`CUDA error`、`RuntimeError: No CUDA-capable device`，模型加载失败。
- **根因定位**：`AutoModel.from_pretrained(..., device_map="auto")` 会默认选 GPU，CPU-only 环境会失败。
- **解决方案**：
-  1. 设置 `CUDA_VISIBLE_DEVICES=""` 让 `device_map` 回退到 CPU。
-  2. 修改 `_run_genos_local` 中 `AutoModel.from_pretrained` 为 `device_map="cpu"`。
-  3. 或改用 `GENOS_MODE=api` 或部署在 GPU 服务器。

## 57. `_extract_sequence` 仍然返回占位符 `ATCG`
- **触发方式**：上传任意 VCF，使用本地 Genos，查看 `logs/run_summary.jsonl`。
- **错误表现**：Genos 输出 summary 说明“local embedding”但没有反映实际序列，score 变化极小。
- **根因定位**：`pipelines/gene_genos.py` 的 `_extract_sequence` 只返回重复 `ATCG`，并未读取参考 FASTA。
- **解决方案**：
-  1. 使用 `pyfaidx` 或 `biopython` 读取真实参考（可配置 `GENOS_REFERENCE_FASTA`）。
-  2. 在 `_extract_sequence` 中传入变异位置和窗口，从 FASTA 取出上下游序列。
-  3. 写单元测试确认输出长度/变异正确，避免空洞 embedding。

## 58. 缺少 `numpy` 导致本地 Genos 报 `ModuleNotFoundError`
- **触发方式**：在干净环境执行 `pip install -r requirements.txt`，但 `numpy` 未被安装。
- **错误表现**：`ModuleNotFoundError: No module named 'numpy'` 在 `pipelines/gene_genos.py` 的 `import numpy as np` 处。
- **根因定位**：requirements 虽然依赖 `torch`/`transformers`，但在某些镜像中没有自动安装 `numpy`。
- **解决方案**：
-  1. 手动 `pip install numpy>=1.25`。
-  2. 或将 `numpy` 添加到 `requirements.txt`，保证 Docker 等环境也有。
-  3. 重建镜像确保 `numpy` 被缓存。

## 59. Genos API 被公司防火墙阻断
- **触发方式**：`GENOS_MODE=api`，部署在企业内网，未配置代理。
- **错误表现**：`genos.exceptions.ApiException` 或 `requests.exceptions.ConnectionError`。
- **根因定位**：Genos API 需要访问外网（如 DCS Cloud），防火墙会拦截。
- **解决方案**：
-  1. 配置 `HTTPS_PROXY`/`HTTP_PROXY` 环境变量供 `genos-client` 使用。
-  2. 申请网络部门放通 Genos 域名。
-  3. 若无法外网，切换 `GENOS_MODE=local` 并下载本地模型。

## 60. 大量变异让 Genos API 超出配额或限速
- **触发方式**：上传几千个变异的 VCF。
- **错误表现**：API 返回 `429 Too Many Requests`、`rate limit exceeded`，pipeline 失败。
- **根因定位**：`_run_genos_api` 对所有变异调用 `variant_predict`，接口按调用数计费或限制。
- **解决方案**：
-  1. 在上传前用 `bcftools view -f PASS` 过滤掉无注释的行。
-  2. 增加 `GENE_MODE=default` 的 fallback，只让 Genos 执行高优先级 variant。
-  3. 与 Genos 客户经理沟通提升配额或使用批量接口。

## 61. Docker Compose 本地模式未挂载模型目录
- **触发方式**：在 `.env` 里 `GENOS_MODE=local` 但 `docker-compose.yml` 未把宿主 `models/Genos-1.2B` 绑定。
- **错误表现**：`OSError: [Errno 2] No such file or directory: '/workspace/models/Genos-1.2B/config.json'`。
- **根因定位**：容器默认路径 `/workspace/models/Genos-1.2B` 没有数据，只挂载 `./models` 才能访问。
- **解决方案**：
-  1. 在 Compose 中加 `volumes: - ./models:/workspace/models`。
-  2. 确保宿主 `models/Genos-1.2B` 目录存在且完整。
-  3. 重新启动 `docker compose` 使挂载生效。

## 62. Genos API 字段名变更触发 `KeyError`
- **触发方式**：Genos 升级后 `score_Pathogenic` 改名导致代码访问失败。
- **错误表现**：`KeyError: 'score_Pathogenic'` 或 `score_Benign` 抛出。
- **根因定位**：`pipelines/gene_genos.py` 直接访问 `result["result"]["score_Pathogenic"]`，没有容错。
- **解决方案**：
-  1. 本地打印 API 的 `result` 字段确认实际键名。
-  2. 改用 `result["result"].get("score_Pathogenic", 0.0)` 等写法。
-  3. 记录 API 版本号并与 Genos 维护者同步字段变更。

## 63. 本地模式下载模型需要 `HUGGINGFACE_TOKEN`
- **触发方式**：`GENOS_MODE=local`，`GENOS_MODEL_PATH` 指向 Hugging Face gated repo，但未设置 token。
- **错误表现**：`HTTPError 403`、`Could not find model`。
- **根因定位**：Genos-1.2B 可能在 Hugging Face 受限制库，`AutoModel.from_pretrained` 需要 token。
- **解决方案**：
-  1. 在 `.env` 加上 `HUGGINGFACE_TOKEN=hf_xxx`。
-  2. 运行 `huggingface-cli login`，将 `~/.huggingface` 挂在容器。
-  3. 或事先在有 token 的机器下载模型，再复制到 `models/Genos-1.2B`。

## 64. Genos 本地模式在 CPU 上非常慢或 OOM
- **触发方式**：在没有 GPU 的开发机启用 `GENOS_MODE=local`。
- **错误表现**：`svc_gene` 持续占用 CPU/内存，甚至被 `OOMKilled`。
- **根因定位**：Genos-1.2B 模型参数量巨大，CPU 运行会耗尽 RAM；`device_map="auto"` 也可能分配 GPU。
- **解决方案**：
-  1. 在 GPU 环境运行，或
-  2. 修改 `_run_genos_local` 使用 `device_map="cpu"`、`torch.set_num_threads(2)`，降低负载。
-  3. 如果仍不行，改用 `GENOS_MODE=api` 引用云端模型。

## 65. `logs/gene.jsonl` 看不到 Genos 相关日志
- **触发方式**：启用 Genos 后查 `logs/gene.jsonl` 却仍只有默认 `model_stack`。
- **错误表现**：难以确认 job 是否真的走了 Genos。
- **根因定位**：只有 `run_gene_genos` 才会调用 `log_step` 写入 `gene_genos`，`GENE_MODE` 还在 `default` 时不会出现。
- **解决方案**：
-  1. 先通过 `docker compose exec agent_core curl http://agent_core:8000/pipeline/{job_id}` 检查 `model_stack` 包含 `Genos`。
-  2. 若没有 Genos 记录，确认 `.env` 里 `GENE_MODE=genos`。
-  3. 更新 `logs/run_summary.jsonl` 以便后续追踪。

## 66. Genos API 需要完整的 `ALT` 字段
- **触发方式**：上传只含 REF 的 VCF 或 ALT 为空的变异。
- **错误表现**：`variant_predict` 返 `400` 或 `client` 抛 `KeyError`。
- **根因定位**：`_parse_vcf` 取 `fields[4].split(",")[0]`，如果 ALT 空值会构造非法请求。
- **解决方案**：
-  1. 在上传前用 `bcftools view -f PASS` 过滤掉无代谢注释的行。
-  2. 用 `awk`/`python` 脚本 discard ALT 为空的 variant。
-  3. 为 `_parse_vcf` 加强校验，跳过缺失 ALT 的行并记录日志。

## 67. 切换 Genos 但测试仍期待旧的 `model_stack`
- **触发方式**：`GENE_MODE=genos`，`tests/test_pipeline.py` 中仍断言 `model_stack` 包含 `EVEscape`/`CADD`。
- **错误表现**：Pytest 报 `AssertionError: model_stack`。
- **根因定位**：测试固定写死 `expected_model_stack`，没有考虑 Genos 模式（`model_stack=["Genos-1.2B-API"]`）。
- **解决方案**：
-  1. 根据 `GENE_MODE` 增加新的 fixture 或条件断言。
-  2. 运行 `pytest -q` 确认 Genos 分支也通过。
-  3. 在文档中提醒修改 schema/测试同步更新。

## 68. Genos API 要求 `reference_genome` 为 `hg19`/`hg38`
- **触发方式**：`.env` 使用 `REFERENCE_GENOME=GRCh38`。
- **错误表现**：API 返回 `Invalid reference genome`。
- **根因定位**：`run_gene_genos` 中把 `reference_genome.lower()` 直接传给 `variant_predict`，Genos Cloud 期待 `hg19`/`hg38`。
- **解决方案**：
-  1. 在 `.env` 设 `REFERENCE_GENOME=hg38`（或 `hg19`）。
-  2. 也可以在代码中增加映射 `GRCh38 -> hg38`。
-  3. 重新提交 job 并确认 API 接受新的 value。

## 69. 需要真实参考 FASTA 才能还原 Genos 本地序列
- **触发方式**：Genos 本地模式运行但 `_extract_sequence` 仍返回 `ATCG`。
- **错误表现**：输出 summary 无法反映真实基因，结果意义有限。
- **根因定位**：`_extract_sequence` 还没有连到参考 FASTA；`pyfaidx` 可以做到这一点。
- **解决方案**：
-  1. 在 `.env` 添加字段如 `GENOS_REFERENCE_FASTA=/workspace/reference/GRCh38.fa`。
-  2. `pip install pyfaidx`（已在 `requirements`）后在 `_extract_sequence` 中通过 `Fasta(reference_path)` 读取序列。
-  3. 日志中记录使用的 FASTA 路径和版本，方便复现。

## 70. 介绍 Genos 但 `.env.example`/README/Streamlit 未更新
- **触发方式**：增加 Genos 配置但没同步文档。
- **错误表现**：新手拿 `.env.example` 配置无法找到 `GENE_MODE`/`GENOS_API_TOKEN` 等字段，部署流程失败。
- **根因定位**：AGENT 指南强调新增字段要同步 `.env.example`、README 和 Streamlit UI，但执行时遗漏了 Genos。
- **解决方案**：
-  1. 确保 `.env.example` 中有 Genos 段落与说明。
-  2. README 中的部署步骤列出开启 Genos 的环境变量与依赖。
-  3. Streamlit 表单或 docs 里加入 “使用 Genos 需先填写 Token” 的提示。

## 汇报建议
- **验证路径**：每次修复后建议执行 `INLINE_SERVICES=true pytest -q`（`README.md:59`）以及 `python scripts/health_check.py --core-only`，确保链路稳定。
- **记录方式**：复现日志请附 `job_id`（见 `data/results/{job}/pipeline_state.json`）与 `logs/run_summary.jsonl` 片段，方便 Mentor 重放分析。
