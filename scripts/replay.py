#!/usr/bin/env python
"""Replay a cached job through the Agent Core pipeline."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import requests

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_RAW = REPO_ROOT / "data" / "raw"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job_id", help="Existing job folder under data/raw/")
    parser.add_argument(
        "--agent-core-url",
        default="http://localhost:8000",
        help="Base URL for Agent Core (default: http://localhost:8000)",
    )
    parser.add_argument("--user-query", default="请基于缓存数据重新生成建议。")
    return parser.parse_args()


def load_cached_files(job_id: str) -> tuple[Path, list[Path]]:
    job_dir = DATA_RAW / job_id
    if not job_dir.exists():
        raise SystemExit(f"Job {job_id} not found under {DATA_RAW}")
    vcf_files = list(job_dir.glob("*.vcf"))
    if not vcf_files:
        raise SystemExit(f"No VCF files found under {job_dir}")
    report_files = [path for path in job_dir.iterdir() if path.suffix.lower() not in {".vcf"}]
    return vcf_files[0], report_files


def main() -> None:
    args = parse_args()
    vcf_path, report_paths = load_cached_files(args.job_id)
    files = {
        "vcf_file": (vcf_path.name, vcf_path.read_bytes(), "text/plain"),
    }
    if report_paths:
        files["report_files"] = (report_paths[0].name, report_paths[0].read_bytes(), "application/octet-stream")

    resp = requests.post(
        f"{args.agent_core_url}/pipeline/run",
        data={"notes": "", "user_query": args.user_query},
        files=files,
        timeout=120,
    )
    if resp.status_code >= 400:
        print(f"Replay failed: {resp.status_code} {resp.text}", file=sys.stderr)
        raise SystemExit(1)
    print(resp.json())


if __name__ == "__main__":
    main()
