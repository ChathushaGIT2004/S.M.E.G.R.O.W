from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any


def catalog_path() -> Path:
    return Path(__file__).resolve().parents[1] / "config" / "business_types.json"


@lru_cache(maxsize=1)
def load_business_type_catalog() -> dict[str, Any]:
    path = catalog_path()
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("groups"), list):
        raise RuntimeError("Invalid SMEGROW business type catalog.")
    return data


def business_type_rows() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for group in load_business_type_catalog().get("groups", []):
        for item in group.get("business_types", []):
            if not isinstance(item, dict):
                continue
            row = dict(item)
            row["group_key"] = group.get("key")
            row["group_label"] = group.get("label")
            rows.append(row)
    return rows


def trained_business_categories() -> tuple[str, ...]:
    return tuple(str(x["code"]).upper() for x in business_type_rows() if x.get("trained", True))


def business_type_aliases() -> dict[str, str]:
    aliases: dict[str, str] = {}
    for item in business_type_rows():
        code = str(item.get("code", "")).upper().strip()
        if not code:
            continue
        aliases[code.lower()] = code
        aliases[str(item.get("label", "")).lower().strip()] = code
        aliases[str(item.get("short_label", "")).lower().strip()] = code
        for alias in item.get("aliases", []) or []:
            value = str(alias).lower().strip()
            if value:
                aliases[value] = code
    return {k: v for k, v in aliases.items() if k}


def normalize_business_category(value: str | None, *, strict: bool = False) -> str:
    if value is None:
        if strict:
            raise ValueError("Business type is required.")
        return "UNKNOWN"

    raw = str(value).strip()
    if not raw:
        if strict:
            raise ValueError("Business type is required.")
        return "UNKNOWN"

    upper = raw.upper().replace("&", "AND").replace("-", "_").replace(" ", "_")
    categories = set(trained_business_categories())
    if upper in categories:
        return upper

    low = raw.lower().strip()
    aliases = business_type_aliases()
    if low in aliases:
        return aliases[low]

    # Backward-compatible matching for older labels such as SPICE_MANUFACTURING.
    normalized_low = low.replace("_", " ").replace("-", " ")
    for alias, category in sorted(aliases.items(), key=lambda x: len(x[0]), reverse=True):
        alias_text = alias.replace("_", " ").replace("-", " ")
        if alias_text and alias_text in normalized_low:
            return category

    if strict:
        raise ValueError(
            f"Unsupported business type '{raw}'. Choose one of the SMEGROW trained business types."
        )
    return upper


def public_business_type_catalog() -> dict[str, Any]:
    data = load_business_type_catalog()
    return {
        "version": data.get("version", 1),
        "catalog_name": data.get("catalog_name"),
        "description": data.get("description"),
        "trained_category_count": len(trained_business_categories()),
        "groups": data.get("groups", []),
    }
