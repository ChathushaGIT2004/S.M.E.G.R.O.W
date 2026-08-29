from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path


def _catalog_path() -> Path:
    # ml/core/categories.py -> project root -> backend/app/config/business_types.json
    return Path(__file__).resolve().parents[2] / "backend" / "app" / "config" / "business_types.json"


@lru_cache(maxsize=1)
def _catalog() -> dict:
    return json.loads(_catalog_path().read_text(encoding="utf-8"))


def _rows() -> list[dict]:
    return [
        item
        for group in _catalog().get("groups", [])
        for item in group.get("business_types", [])
        if isinstance(item, dict)
    ]


CATEGORIES = [str(item["code"]).upper() for item in _rows() if item.get("trained", True)]
ALIASES = {}
for item in _rows():
    code = str(item.get("code", "")).upper().strip()
    if not code:
        continue
    ALIASES[code.lower()] = code
    for value in [item.get("label"), item.get("short_label"), *(item.get("aliases") or [])]:
        key = str(value or "").lower().strip()
        if key:
            ALIASES[key] = code


def normalize_business_category(value: str | None) -> str:
    if value is None:
        return "UNKNOWN"
    raw = str(value).strip()
    if not raw:
        return "UNKNOWN"
    upper = raw.upper().replace("&", "AND").replace("-", "_").replace(" ", "_")
    if upper in CATEGORIES:
        return upper
    low = raw.lower().strip()
    if low in ALIASES:
        return ALIASES[low]
    normalized_low = low.replace("_", " ").replace("-", " ")
    for key, category in sorted(ALIASES.items(), key=lambda x: len(x[0]), reverse=True):
        if key.replace("_", " ").replace("-", " ") in normalized_low:
            return category
    return upper
