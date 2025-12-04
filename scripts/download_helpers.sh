#!/usr/bin/env bash
set -euo pipefail

# Helper functions for bootstrap scripts.

ensure_dir() {
  local target_dir="$1"
  mkdir -p "$target_dir"
}

download_with_resume() {
  local url="$1"
  local output_path="$2"
  local aria_flags="${ARIA2_FLAGS:---max-connection-per-server=8 --continue=true}"
  ensure_dir "$(dirname "$output_path")"

  if command -v aria2c >/dev/null 2>&1; then
    aria2c $aria_flags -o "$(basename "$output_path")" -d "$(dirname "$output_path")" "$url"
  elif command -v wget >/dev/null 2>&1; then
    wget -c "$url" -O "$output_path"
  elif command -v curl >/dev/null 2>&1; then
    curl -L -C - "$url" -o "$output_path"
  else
    echo "No downloader (aria2c/wget/curl) is available." >&2
    return 2
  fi
}

sha256_file() {
  local file="$1"
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$file" | awk '{print $1}'
  elif command -v shasum >/dev/null 2>&1; then
    shasum -a 256 "$file" | awk '{print $1}'
  else
    python - <<'PY'
import hashlib, sys
path = sys.argv[1]
sha = hashlib.sha256()
with open(path, 'rb') as fh:
    for chunk in iter(lambda: fh.read(1024 * 1024), b''):
        sha.update(chunk)
print(sha.hexdigest())
PY
  fi
}

timestamp_iso8601() {
  date -u +"%Y-%m-%dT%H:%M:%SZ"
}
