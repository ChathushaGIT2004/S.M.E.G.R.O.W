from __future__ import annotations

import json
from pathlib import Path
import pandas as pd

from .config import MANIFEST

DESCRIPTION_ALIASES = ("description", "expense_description", "details", "text", "memo", "narration")
CATEGORY_ALIASES = ("category", "expense_type", "expense_category", "label", "class")
AMOUNT_ALIASES = ("amount", "expense_amount", "value")
BUSINESS_CATEGORY_ALIASES = ("business_category", "industry", "business_type")


def _pick_column(df: pd.DataFrame, aliases: tuple[str, ...]) -> str | None:
    lowered = {str(c).strip().lower(): c for c in df.columns}
    for alias in aliases:
        if alias in lowered:
            return lowered[alias]
    return None


def _read_file(path: Path, sheet_name: str | None = None) -> pd.DataFrame:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(path)
    if suffix in {".xlsx", ".xls"}:
        return pd.read_excel(path, sheet_name=sheet_name or 0)
    if suffix in {".json", ".jsonl"}:
        return pd.read_json(path, lines=suffix == ".jsonl")
    raise ValueError(f"Unsupported expense dataset type: {path.suffix}")


def load_expense_training(manifest_path: Path = MANIFEST) -> tuple[pd.DataFrame, list[dict]]:
    if not manifest_path.exists():
        raise FileNotFoundError(
            f"Expense dataset manifest not found: {manifest_path}. "
            "Add real labelled expense data before training M14."
        )

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = manifest.get("datasets", [])
    if not entries:
        raise ValueError("M14 datasets.json contains no datasets. Add at least one labelled dataset.")

    frames: list[pd.DataFrame] = []
    sources: list[dict] = []
    base = manifest_path.parent

    for entry in entries:
        if entry.get("enabled", True) is False:
            continue
        raw_path = Path(entry["path"])
        path = raw_path if raw_path.is_absolute() else (base / raw_path).resolve()
        if not path.exists():
            raise FileNotFoundError(f"Expense training dataset not found: {path}")

        df = _read_file(path, entry.get("sheet"))
        description_col = entry.get("description_column") or _pick_column(df, DESCRIPTION_ALIASES)
        category_col = entry.get("category_column") or _pick_column(df, CATEGORY_ALIASES)
        amount_col = entry.get("amount_column") or _pick_column(df, AMOUNT_ALIASES)
        business_category_col = entry.get("business_category_column") or _pick_column(df, BUSINESS_CATEGORY_ALIASES)

        if not description_col or not category_col:
            raise ValueError(
                f"{path.name} must include a description/text column and a category/label column."
            )

        out = pd.DataFrame({
            "description": df[description_col],
            "category": df[category_col],
        })
        out["amount"] = df[amount_col] if amount_col else None
        out["business_category"] = df[business_category_col] if business_category_col else None
        frames.append(out)
        sources.append({
            "name": entry.get("name") or path.name,
            "path": str(path),
            "rows": int(len(out)),
            "source": entry.get("source"),
            "license": entry.get("license"),
        })

    if not frames:
        raise ValueError("No enabled M14 expense datasets were loaded.")

    return pd.concat(frames, ignore_index=True), sources
