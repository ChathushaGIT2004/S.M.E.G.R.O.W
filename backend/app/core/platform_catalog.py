from __future__ import annotations

import json
import os
import re
import threading
from copy import deepcopy
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

_CATALOG_LOCK = threading.RLock()
_KIND_MAP = {
    "FEATURE": "feature_tags",
    "AI": "ai_tags",
    "PERMISSION": "permission_tags",
    "ROLE": "role_tags",
    "ROLE_PROFILE": "role_profiles",
}


def _default_path() -> Path:
    # backend/app/core/platform_catalog.py -> backend/app/config/platform_catalog.json
    return Path(__file__).resolve().parents[1] / "config" / "platform_catalog.json"


def catalog_path() -> Path:
    raw = os.getenv("SMEGROW_PLATFORM_CATALOG")
    return Path(raw).expanduser().resolve() if raw else _default_path()


def _empty_catalog() -> dict[str, Any]:
    return {
        "version": 1,
        "feature_tags": [],
        "ai_tags": [],
        "permission_tags": [],
        "role_tags": [],
        "role_profiles": [],
    }


def load_catalog() -> dict[str, Any]:
    path = catalog_path()
    with _CATALOG_LOCK:
        if not path.exists():
            return _empty_catalog()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return _empty_catalog()
        if not isinstance(data, dict):
            return _empty_catalog()
        base = _empty_catalog()
        base.update(data)
        for section in _KIND_MAP.values():
            if not isinstance(base.get(section), list):
                base[section] = []
        return base


def save_catalog(catalog: dict[str, Any]) -> dict[str, Any]:
    path = catalog_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = deepcopy(catalog)
    payload["version"] = int(payload.get("version") or 1) + 1
    with _CATALOG_LOCK:
        with NamedTemporaryFile("w", encoding="utf-8", dir=str(path.parent), delete=False, suffix=".tmp") as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
            temp_path = Path(handle.name)
        temp_path.replace(path)
    return payload


def section_for_kind(kind: str) -> str:
    normalized = str(kind or "").upper().strip()
    if normalized not in _KIND_MAP:
        raise ValueError(f"Unsupported catalog tag kind: {kind}")
    return _KIND_MAP[normalized]


def normalize_key(kind: str, value: str) -> str:
    value = str(value or "").strip()
    if not value:
        raise ValueError("Tag key is required.")
    if str(kind).upper() == "FEATURE":
        key = re.sub(r"[^a-z0-9_]+", "_", value.lower()).strip("_")
    else:
        key = re.sub(r"[^A-Z0-9_]+", "_", value.upper()).strip("_")
    if not key:
        raise ValueError("Tag key must contain letters or numbers.")
    return key


def tags(kind: str, *, include_inactive: bool = True) -> list[dict[str, Any]]:
    section = section_for_kind(kind)
    rows = [dict(x) for x in load_catalog().get(section, []) if isinstance(x, dict)]
    if not include_inactive:
        rows = [x for x in rows if bool(x.get("active", True))]
    return rows


def find_tag(kind: str, key: str) -> dict[str, Any] | None:
    normalized = normalize_key(kind, key)
    for item in tags(kind):
        if str(item.get("key", "")).upper() == normalized.upper():
            return item
    return None


def upsert_tag(kind: str, item: dict[str, Any], *, original_key: str | None = None) -> dict[str, Any]:
    section = section_for_kind(kind)
    catalog = load_catalog()
    rows = list(catalog.get(section, []))
    key = normalize_key(kind, item.get("key") or original_key or "")
    original_norm = normalize_key(kind, original_key) if original_key else key
    payload = dict(item)
    payload["key"] = key
    payload.setdefault("label", key.replace("_", " ").title())
    payload.setdefault("active", True)
    payload.setdefault("locked", False)
    found = None
    for index, row in enumerate(rows):
        row_key = str(row.get("key", ""))
        if row_key.upper() == original_norm.upper():
            found = index
            if bool(row.get("locked")) and key.upper() != row_key.upper():
                raise ValueError("Locked tag keys cannot be renamed.")
            payload["locked"] = bool(row.get("locked", payload.get("locked", False)))
            break
    if found is None:
        if any(str(x.get("key", "")).upper() == key.upper() for x in rows):
            raise ValueError("A tag with this key already exists.")
        rows.append(payload)
    else:
        if key.upper() != original_norm.upper() and any(str(x.get("key", "")).upper() == key.upper() for i, x in enumerate(rows) if i != found):
            raise ValueError("A tag with this key already exists.")
        rows[found] = payload
    catalog[section] = rows
    save_catalog(catalog)
    return payload


def delete_tag(kind: str, key: str) -> None:
    section = section_for_kind(kind)
    catalog = load_catalog()
    normalized = normalize_key(kind, key)
    rows = list(catalog.get(section, []))
    for row in rows:
        if str(row.get("key", "")).upper() == normalized.upper() and bool(row.get("locked")):
            raise ValueError("This tag is protected and cannot be deleted.")
    filtered = [x for x in rows if str(x.get("key", "")).upper() != normalized.upper()]
    if len(filtered) == len(rows):
        raise KeyError(key)
    catalog[section] = filtered
    save_catalog(catalog)


def core_roles() -> tuple[str, ...]:
    rows = tags("ROLE", include_inactive=False)
    keys = [str(x.get("key", "")).upper() for x in rows if x.get("key")]
    # Safety fallback: these semantics are required throughout SMEGROW.
    return tuple(keys or ["OWNER", "PARTNER", "EMPLOYEE"])


def role_profiles(role: str) -> dict[str, set[str]]:
    role = str(role or "EMPLOYEE").upper()
    result: dict[str, set[str]] = {}
    for item in tags("ROLE_PROFILE", include_inactive=False):
        if str(item.get("role", "")).upper() != role:
            continue
        key = str(item.get("key", "")).upper()
        if not key:
            continue
        result[key] = {str(p).upper() for p in (item.get("permissions") or []) if str(p).strip()}
    return result


def role_profile_names(role: str) -> tuple[str, ...]:
    return tuple(role_profiles(role).keys())


def assignable_permissions(role: str) -> set[str]:
    role = str(role or "EMPLOYEE").upper()
    result: set[str] = set()
    for item in tags("PERMISSION", include_inactive=False):
        if bool(item.get("locked")):
            continue
        scopes = {str(x).upper() for x in (item.get("roles") or [])}
        if not scopes or role in scopes:
            key = str(item.get("key", "")).upper().strip()
            if key:
                result.add(key)
    return result


def feature_catalog() -> list[dict[str, Any]]:
    return tags("FEATURE", include_inactive=False)


def ai_catalog() -> list[dict[str, Any]]:
    return tags("AI", include_inactive=False)
