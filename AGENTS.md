# Repository Guidelines

## Project Structure & Module Organization
`agent_core/` hosts the FastAPI orchestrator (`/pipeline/run`, `/pipeline/{job_id}`), `services/` contains the five model services (OCR, Gene, Medical, Intervention, Dialogue), and `pipelines/` keeps the shared processing logic so inline mode and Docker behave identically. `shared/` exposes utilities (`pii.py`, `schemas.py`, `utils.py`, `logs.py`), `streamlit_app/` renders the demo UI, and `scripts/` stores helper tooling (`bootstrap_models.sh`, `download_helpers.sh`, `metrics_snapshot.py`). Uploaded artifacts live under `data/raw/{job}/`, JSON results + pipeline states under `data/results/{job}/`, and every service appends audit-friendly JSONL logs to `logs/` (`ocr.jsonl`, `gene.jsonl`, `run_summary.jsonl`, `model_audit.jsonl`).

## Build, Test, and Development Commands
Use docker-compose for spec-accurate deployments: `docker compose up --build` launches the Agent Core, five services, and Streamlit (ports 8000 + 8081-8085 + 8501). For local debugging run inline mode: `INLINE_SERVICES=true uvicorn agent_core.app:app --reload`. The Streamlit app points to `http://localhost:8000` (override via `AGENT_CORE_URL`). Bootstrap models with `chmod +x scripts/*.sh && ALLOW_COMMERCIAL=true ./scripts/bootstrap_models.sh` (or `--dry-run` for license checks). Always finish with `pytest -q`.

## Coding Style & Naming Conventions
Use 4-space indents, snake_case, and Pydantic models from `shared/schemas.py`. Avoid duplicating business logic—service endpoints should simply parse HTTP payloads, call the corresponding `pipelines/*` function, persist JSON via `services/common.py`, and log through `shared/logs.py`. Configuration must flow through env vars (`GENE_MODEL_STACK`, `OCR_ENGINE`, per-service URLs). When adding fields to responses, adjust the shared schemas plus `.env.example`, README, and Streamlit UI to keep everything in sync.

## Testing Guidelines
`tests/test_pipeline.py` enforces inline end-to-end behavior: it posts the sample VCF/report pair, ensures each stage returns the MVP schema (`model_stack`, `score_sources`, disclaimer), and verifies `GET /pipeline/{job_id}` snapshots. Add targeted tests for any new schema, service, or fallback mode—expose fixtures in the same module unless reused broadly. Failures must block merges; capture `job_id` and payloads when filing bugs so `data/results/{job}` can be replayed manually.

## Commit & Pull Request Guidelines
Use short, imperative commit subjects (e.g., `feat: add intervention logger`). Group unrelated changes into separate commits and keep first lines <72 chars. PRs should link back to MVP tasks, describe schema/API impacts, note new env vars (`INLINE_SERVICES`, `AGENT_CORE_URL`, `GENE_MODE`), and include proof of `pytest -q` + (when relevant) a `docker compose up` smoke log or Streamlit screenshot. Mention any updates to `agent_model_list_open_source.csv` or bootstrap scripts explicitly.

## Security & Configuration Tips
Never commit real secrets—copy `.env.example`, fill in `HUGGINGFACE_TOKEN`, and review `ALLOW_COMMERCIAL` before running `bootstrap_models.sh`. Keep `PII_SALT` unique per environment so OCR redactions remain irreversible, and rotate it before sharing logs. Dialogue replies and the Streamlit header already append the mandatory “仅供内部测试” disclaimer; do not remove it. Audit model downloads regularly via `logs/model_audit.jsonl` and summarize compliance-sensitive modifications in PR descriptions.
