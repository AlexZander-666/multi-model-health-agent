import csv
from pathlib import Path
from typing import Dict, List

from shared.utils import BASE_DIR

CATALOG_PATH = BASE_DIR / "agent_model_list_open_source.csv"


def _load_catalog() -> List[Dict[str, str]]:
    if not CATALOG_PATH.exists():
        return []
    with CATALOG_PATH.open(encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        return [row for row in reader]


CATALOG = _load_catalog()


def models_for_role(prefix: str) -> List[Dict[str, str]]:
    return [row for row in CATALOG if row.get("role", "").startswith(prefix)]
