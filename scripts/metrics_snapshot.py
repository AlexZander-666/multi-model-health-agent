#!/usr/bin/env python
"""Quick metrics snapshot for local JSONL logs."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
LOG_DIR = REPO_ROOT / "logs"


def iter_logs():
    for path in LOG_DIR.glob("*.jsonl"):
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    yield path.name, json.loads(line)
                except json.JSONDecodeError:
                    continue


def main():
    service_counts = defaultdict(Counter)
    for filename, entry in iter_logs():
        service = entry.get("service", filename.replace(".jsonl", ""))
        status = entry.get("status") or entry.get("mode") or entry.get("event", "unknown")
        service_counts[service][status] += 1
    for service, counter in service_counts.items():
        print(f"[{service}]")
        for key, value in counter.most_common():
            print(f"  {key}: {value}")
    if not service_counts:
        print("No log entries found in logs/*.jsonl")


if __name__ == "__main__":
    main()
