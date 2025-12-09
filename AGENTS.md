# Repository Guidelines

## Project Layout & Assets
- `agent_core/`: FastAPI orchestrator for `/pipeline/run`, `/pipeline/{job_id}`, and health/ready endpoints. Inline mode imports `pipelines/*` to mirror container behavior.
- `services/`: Five FastAPI microservices (`ocr`, `gene`, `medical`, `intervention`, `dialogue`). Each parses payloads, calls the matching `pipelines/*`, persists JSON via `services/common.py`, and appends JSONL lines to `logs/<service>.jsonl`.
- `pipelines/`: Shared business logic for inline + Docker, including `gene_genos.py` (Genos-1.2B). Keep inference helpers here to avoid duplication across services or scripts.
- `shared/`: Core utilities (`schemas.py`, `pii.py`, `logs.py`, `utils.py`). Schema changes must be reflected in `.env.example`, README, Streamlit UI, and docs; use `model_dump()` (Pydantic v2).
- `streamlit_app/`: Demo UI pointing to `AGENT_CORE_URL` (default `http://localhost:8000`) with the required “仅供内部测试” disclaimer; state is driven by `GET /pipeline/{job_id}`.
- `scripts/`: Tooling such as `bootstrap_models.sh`, `download_helpers.sh`, `metrics_snapshot.py`, `health_check.py`, `replay.py`, `validate_project.py`, `deploy_tencent.sh`, and Genos helpers (`deploy_genos_local.py/.bat`). Run `chmod +x scripts/*.sh` on Unix before use.
- Data + artifacts: uploads in `data/raw/{job_id}/`, results + pipeline snapshots in `data/results/{job_id}/`, audit logs in `logs/` (`ocr.jsonl`, `gene.jsonl`, `run_summary.jsonl`, `model_audit.jsonl`), Git-ignored models under `models/`, samples in `demo/samples/`, and specs in `docs/` (design, requirements, tasks, Genos, deployment checklist).

## Run, Build, and Bootstrap
- Inline dev/test (fast path): `python -m venv .venv && source .venv/bin/activate` (or `Scripts\\activate` on Windows), `pip install -r requirements.txt`, `cp .env.example .env`, then `INLINE_SERVICES=true uvicorn agent_core.app:app --reload`.
- Docker Compose (spec-accurate): `docker compose up --build` (or `-d`) starts Agent Core, five services, and Streamlit (ports 8000 + 8081-8085 + 8501) sharing `./data`, `./logs`, and `./models`. Follow with `python scripts/health_check.py --wait --timeout 120`.
- Models + downloads: `chmod +x scripts/*.sh && ./scripts/bootstrap_models.sh --dry-run` for license gating, then `ALLOW_COMMERCIAL=true ./scripts/bootstrap_models.sh` (records to `logs/model_audit.jsonl`). Genos: set `GENE_MODE=genos` with `GENOS_MODE=api|local`; `GENOS_API_TOKEN` is required for API mode and `GENOS_MODEL_PATH` applies to local downloads.
- Deployment helpers: `scripts/deploy_tencent.sh` automates Tencent Cloud steps; see `docs/DEPLOYMENT_CHECKLIST.md` and `docs/腾讯云部署功能说明.md`. `scripts/deploy_genos_local.*` stages Genos local inference; `SERVICE_TIMEOUT_SECONDS` can be increased for GPU inference on cloud runs.

## Coding Style & Implementation Notes
- Use 4-space indents and snake_case. Rely on `shared/schemas.py` Pydantic v2 models (`model_dump()` instead of `.dict()`), and keep responses carrying `model_stack`, `score_sources`, `mode`, and required disclaimers.
- Service endpoints stay thin: parse inputs, delegate to `pipelines/*`, persist via `services/common.py`, log via `shared/logs.py`/`log_step()`, and avoid duplicating business logic in scripts.
- Configuration flows through env vars only (e.g., `GENE_MODE`, `GENOS_MODE`, `OCR_ENGINE`, `DIALOGUE_MODE`, service URLs, `SERVICE_TIMEOUT_SECONDS`); keep defaults in `.env.example`.
- OCR must use `shared/pii.py` redaction; keep `PII_SALT` unique per environment. Dialogue replies and Streamlit headers must retain the “仅供内部测试/以上内容仅供测试，不构成医疗建议” disclaimers.
- When adding fields or changing schemas, update `.env.example`, README, docs, Streamlit UI, tests, and `agent_model_list_open_source.csv`/bootstrap scripts if model lists change.

## Testing Guidelines
- Default check: `INLINE_SERVICES=true pytest -q` (uses sample VCF/report in `demo/samples/` and mirrors inline vs container behavior).
- `tests/test_pipeline.py` exercises end-to-end flow and asserts MVP fields (`model_stack`, `score_sources`, disclaimer) plus `GET /pipeline/{job_id}` snapshots; keep it green before merging.
- `tests/test_services.py` and `tests/test_schemas.py` guard service wrappers and shared models. `tests/test_gene_genos.py` validates Genos parsing; API-mode cases skip unless `GENOS_API_TOKEN` and `genos-client` are available.
- For deployments, run `python scripts/health_check.py --wait --timeout 120` after Compose, and capture `job_id` plus `data/results/{job_id}` artifacts when triaging failures.

## Commit & Pull Request Guidelines
- Use short, imperative commit subjects (e.g., `feat: add intervention logger`), keep first lines <72 chars, and avoid bundling unrelated changes.
- In PRs, describe schema/API impacts, note env var additions (`INLINE_SERVICES`, `AGENT_CORE_URL`, `GENE_MODE`, `GENOS_MODE`, `SERVICE_TIMEOUT_SECONDS`, etc.), and include proof of `pytest -q` plus any Compose or Streamlit smoke checks.
- Call out edits to `agent_model_list_open_source.csv`, `scripts/bootstrap_models.sh`, deployment scripts, or config files explicitly.

## Security & Compliance Tips
- Never commit real secrets—copy `.env.example`, fill `HUGGINGFACE_TOKEN`/`GENOS_API_TOKEN` locally, and set `ALLOW_COMMERCIAL` deliberately before running `bootstrap_models.sh`.
- Keep `PII_SALT` unique per environment so OCR redactions remain irreversible. Dialogue and Streamlit already append the mandatory disclaimer; do not remove it. Logs stay local (`logs/*.jsonl`); review `logs/model_audit.jsonl` regularly for download audits.
