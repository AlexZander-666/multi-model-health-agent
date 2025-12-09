#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
MODEL_LIST_PATH="${MODEL_LIST_PATH:-${REPO_ROOT}/agent_model_list_open_source.csv}"
AUDIT_FILE="${REPO_ROOT}/logs/model_audit.jsonl"
RETRY_FILE="${REPO_ROOT}/logs/bootstrap_retries.txt"
DRY_RUN=false

export AUDIT_FILE RETRY_FILE

if [[ "${1:-}" == "--dry-run" ]]; then
  DRY_RUN=true
  shift || true
fi

source "${SCRIPT_DIR}/download_helpers.sh"

if [[ -f "${REPO_ROOT}/.env" ]]; then
  set -o allexport
  # shellcheck disable=SC1090
  source "${REPO_ROOT}/.env"
  set +o allexport
fi

ALLOW_COMMERCIAL="${ALLOW_COMMERCIAL:-false}"
HUGGINGFACE_TOKEN="${HUGGINGFACE_TOKEN:-}"

mkdir -p "$(dirname "$AUDIT_FILE")"
touch "$AUDIT_FILE" "$RETRY_FILE"

log_audit() {
  local model_id="$1"
  local download_command="$2"
  local license="$3"
  local license_check="$4"
  local source_url="$5"
  local sha="$6"
  local download_method="$7"
  local checked_at
  checked_at="$(timestamp_iso8601)"

  MODEL_ID="$model_id" \
  DOWNLOAD_CMD="$download_command" \
  LICENSE_TEXT="$license" \
  LICENSE_CHECK="$license_check" \
  SOURCE_URL="$source_url" \
  SHA_VALUE="$sha" \
  DOWNLOAD_METHOD="$download_method" \
  CHECKED_AT="$checked_at" \
  python3 - <<'PY'
import json, os, pathlib
path = pathlib.Path(os.environ["AUDIT_FILE"])
sha_value = os.environ.get("SHA_VALUE")
if not sha_value:
    sha_value = None
entry = {
    "model_id": os.environ["MODEL_ID"],
    "download_command": os.environ["DOWNLOAD_CMD"],
    "license": os.environ["LICENSE_TEXT"],
    "license_check": os.environ["LICENSE_CHECK"],
    "source": os.environ["SOURCE_URL"],
    "sha256": sha_value,
    "download_method": os.environ["DOWNLOAD_METHOD"],
    "checked_at": os.environ["CHECKED_AT"],
}
with path.open("a", encoding="utf-8") as fh:
    fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
PY
}

record_retry() {
  local cmd="$1"
  echo "$cmd" >> "$RETRY_FILE"
}

slugify() {
  echo "$1" | tr '[:upper:]' '[:lower:]' | sed -E 's#[^a-z0-9]+#-#g;s#(^-|-$)##g'
}

hf_parse_repo_id() {
  python3 - "$1" <<'PY'
import sys
from urllib.parse import urlparse
url = urlparse(sys.argv[1])
parts = [p for p in url.path.split('/') if p]
if len(parts) >= 2:
    print(f"{parts[-2]}/{parts[-1]}")
else:
    print("")
PY
}

hf_license() {
  local repo_url="$1"
  local repo_id
  repo_id="$(hf_parse_repo_id "$repo_url")"
  if [[ -z "$repo_id" ]]; then
    echo ""
    return
  fi
  python3 - "$repo_id" <<'PY'
import os, sys
repo_id = sys.argv[1]
try:
    from huggingface_hub import model_info
except Exception:
    print("")
    raise SystemExit(0)
token = os.environ.get("HUGGINGFACE_TOKEN")
try:
    info = model_info(repo_id, token=token)
    license_text = (
        (info.cardData or {}).get("license")
        or info.license
        or ""
    )
    print(license_text or "")
except Exception:
    print("")
PY
}

dir_hash() {
  python3 - "$1" <<'PY'
import hashlib, os, sys
base = sys.argv[1]
sha = hashlib.sha256()
if os.path.isfile(base):
    with open(base, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b''):
            sha.update(chunk)
else:
    for root, _, files in os.walk(base):
        files.sort()
        for name in files:
            path = os.path.join(root, name)
            sha.update(path.replace(base, "", 1).encode())
            with open(path, 'rb') as fh:
                for chunk in iter(lambda: fh.read(1024 * 1024), b''):
                    sha.update(chunk)
print(sha.hexdigest())
PY
}

process_download() {
  local source_url="$1"
  local download_command="$2"
  local target_dir="$3"
  local method="$4"

  ensure_dir "$target_dir"

  if [[ "$DRY_RUN" == true ]]; then
    echo "[dry-run] Skipping download for $source_url"
    echo ""
    return
  fi

  if [[ -f "$target_dir/.complete" ]]; then
    echo "[info] $target_dir already bootstrapped"
    return
  fi

  set +e
  case "$method" in
    hf_hub)
      python3 - "$source_url" "$target_dir" <<'PY'
import os, sys, pathlib
repo_url, target_dir = sys.argv[1:3]
from pathlib import Path
from urllib.parse import urlparse
try:
    from huggingface_hub import snapshot_download
except ImportError:
    raise SystemExit("huggingface_hub is required for hf downloads")
parts = [p for p in urlparse(repo_url).path.split('/') if p]
if len(parts) < 2:
    raise SystemExit("Invalid huggingface URL")
repo_id = f"{parts[-2]}/{parts[-1]}"
snapshot_download(
    repo_id,
    local_dir=Path(target_dir),
    token=os.environ.get("HUGGINGFACE_TOKEN"),
    resume_download=True,
    local_dir_use_symlinks=False,
)
PY
      ;;
    git)
      if [[ -d "$target_dir/.git" ]]; then
        git -C "$target_dir" pull --ff-only
      else
        git clone --depth=1 "$source_url" "$target_dir"
      fi
      ;;
    wget|aria2|curl)
      local url="$source_url"
      local filename
      filename="$(basename "$url")"
      download_with_resume "$url" "$target_dir/$filename"
      ;;
    command)
      bash -c "$download_command"
      ;;
    *)
      echo "Unknown download method $method" >&2
      ;;
  esac
  local status=$?
  set -e

  if [[ $status -ne 0 ]]; then
    echo "Download failed for $source_url" >&2
    record_retry "$download_command"
    return $status
  fi

  touch "$target_dir/.complete"
}

if [[ ! -f "$MODEL_LIST_PATH" ]]; then
  echo "Model list file not found: $MODEL_LIST_PATH" >&2
  exit 1
fi


DELIM=$'\x1e'

while IFS=$DELIM read -r recommended_model repo_url mirror_url download_command recommended_version license_excerpt notes; do
  [[ -z "$recommended_model" ]] && continue

  source_url="$repo_url"
  [[ -z "$source_url" && -n "$mirror_url" ]] && source_url="$mirror_url"

  slug="$(slugify "$recommended_model")"
  target_dir="${REPO_ROOT}/models/${slug}"
  method="command"

  if [[ "$source_url" == *"huggingface.co"* ]]; then
    method="hf_hub"
  elif [[ "$source_url" == *"github.com"* ]] || [[ "$source_url" == *.git ]]; then
    method="git"
  elif [[ "$source_url" == http* ]]; then
    method="wget"
  fi

  license_text="$license_excerpt"
  if [[ "$source_url" == *"huggingface.co"* ]]; then
    fetched_license="$(hf_license "$source_url")"
    if [[ -n "$fetched_license" ]]; then
      license_text="$fetched_license"
    fi
  fi

  license_check="ok"
  if [[ "${license_text,,}" == *"non-commercial"* ]] && [[ "${ALLOW_COMMERCIAL,,}" != "true" ]]; then
    license_check="fail"
    log_audit "$recommended_model" "$download_command" "$license_text" "$license_check" "$source_url" "" "$method"
    echo "License gating failed for $recommended_model (non-commercial use only)" >&2
    exit 2
  fi

  if [[ "$DRY_RUN" == false ]]; then
    if ! process_download "$source_url" "$download_command" "$target_dir" "$method"; then
      log_audit "$recommended_model" "$download_command" "$license_text" "warn" "$source_url" "" "$method"
      continue
    fi
    sha_value="$(dir_hash "$target_dir")"
  else
    sha_value=""
  fi

  log_audit "$recommended_model" "$download_command" "$license_text" "$license_check" "$source_url" "$sha_value" "$method"
done < <(python3 - <<PY
import csv, sys, pathlib
delim = "\x1e"
path = pathlib.Path(r"""$MODEL_LIST_PATH""")
with path.open(encoding="utf-8") as fh:
    reader = csv.DictReader(fh)
    for row in reader:
        values = [
            row.get("recommended_model", "").replace(delim, " "),
            row.get("repo_or_hf_url", "").replace(delim, " "),
            row.get("hf_mirror_url", "").replace(delim, " "),
            row.get("download_command", "").replace(delim, " "),
            row.get("recommended_version", "").replace(delim, " "),
            row.get("license_excerpt", "").replace(delim, " "),
            row.get("notes", "").replace(delim, " "),
        ]
        print(delim.join(values))
PY
)

echo "Bootstrap complete (dry-run=${DRY_RUN}). Audit log: $AUDIT_FILE"


# =============================================================================
# Genos-1.2B Model (optional - only for local mode)
# =============================================================================
echo ""
echo "=== Genos-1.2B (optional for local inference) ==="
if [[ "${GENOS_MODE:-api}" == "local" ]]; then
    GENOS_DIR="${REPO_ROOT}/models/Genos-1.2B"
    if [[ ! -d "$GENOS_DIR" ]] || [[ ! -f "$GENOS_DIR/.complete" ]]; then
        echo "Downloading Genos-1.2B..."
        if [[ "$DRY_RUN" == false ]]; then
            ensure_dir "$GENOS_DIR"
            git clone https://huggingface.co/BGI-HangzhouAI/Genos-1.2B "$GENOS_DIR"
            touch "$GENOS_DIR/.complete"
            sha_value="$(dir_hash "$GENOS_DIR")"
            log_audit "Genos-1.2B" "git clone https://huggingface.co/BGI-HangzhouAI/Genos-1.2B" "MIT License" "ok" "https://huggingface.co/BGI-HangzhouAI/Genos-1.2B" "$sha_value" "git"
        else
            echo "[dry-run] Would download Genos-1.2B"
        fi
    else
        echo "Genos-1.2B already exists, skipping."
    fi
else
    echo "GENOS_MODE=${GENOS_MODE:-api}, skipping local model download."
    echo "For API mode, install SDK: pip install genos-client"
    echo "Get API token from: https://cloud.stomics.tech"
fi
