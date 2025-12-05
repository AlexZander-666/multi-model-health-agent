# Project File Organization

This project follows the structure described in `AGENTS.md`. Keeping files and helpers well-organized makes onboarding faster for new collaborators and keeps Docker/inline runs consistent.

| Path | Description |
| --- | --- |
| `agent_core/` | FastAPI orchestrator hosting `/pipeline/run` and `/pipeline/{job_id}` plus health/readiness endpoints. |
| `services/` | Five FastAPI services (`ocr`, `gene`, `medical`, `intervention`, `dialogue`). Each service simply parses payloads, calls the matching `pipelines/*` helper, writes results via `services/common.py`, and logs through `shared/logs.py`. |
| `pipelines/` | Business logic shared across inline mode and the service containers. Keep any new inference helpers here so services stay thin. |
| `shared/` | Utilities such as `pii.py`, `schemas.py`, `logs.py`, and `utils.py`. Any new schema fields must be added here (plus mirrored in `.env.example`, README, Streamlit UI). |
| `streamlit_app/` | Demo UI that points to `http://localhost:8000` by default and appends the required “仅供内部测试” disclaimer to all replies. |
| `scripts/` | Bootstrap, download, deployment, and health/metric tooling. Scripts assume Bash on Linux/macOS unless otherwise noted (use Git Bash/WSL on Windows). Keep `chmod +x scripts/*.sh` updated before running. |
| `data/raw/{job}/` | Uploaded VCF/reports per job. Agent Core caches uploads here prior to processing. |
| `data/results/{job}/` | JSON outputs and pipeline state snapshots that allow `GET /pipeline/{job_id}` to replay historical runs. |
| `logs/` | Service audit logs (`*.jsonl`), `run_summary.jsonl`, and `model_audit.jsonl`. Avoid deleting these files manually so auditing scripts can append safely. |
| `docs/` | Specifications (`design.md`, `requirements.md`, `tasks.md`, billing notes). Place any new guides here (e.g., Genos integration docs already live inside this folder). |
| `demo/samples/` | Sample VCF/report files required by tests and the Streamlit “load samples” button. Do not remove them; `tests/test_pipeline.py` depends on their presence. |
| `models/` | Git-ignored payloads created by `scripts/bootstrap_models.sh`. Always run that script with `ALLOW_COMMERCIAL=true` (or `--dry-run` first) before referencing large models. |

### Keeping the layout tidy

- New schema fields → update `shared/schemas.py`, `.env.example`, README, and Streamlit UI inputs.
- Scripts should not duplicate pipeline/business logic; services must call the helpers in `pipelines/`.
- Always finish local work with `INLINE_SERVICES=true pytest -q` per the testing guidelines in AGENTS to ensure inline and container modes stay aligned.
- Document any env vars you add (e.g., `INLINE_SERVICES`, `AGENT_CORE_URL`, `GENE_MODE`) inside `docs/` and mention them in `.env.example`.
