from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd


class DatasetManifestError(ValueError):
    pass


def load_manifest(manifest_path: str | Path) -> dict[str, Any]:
    path = Path(manifest_path).resolve()
    if not path.exists():
        raise FileNotFoundError(f"Dataset manifest not found: {path}")

    with path.open("r", encoding="utf-8") as fh:
        manifest = json.load(fh)

    if not isinstance(manifest, dict):
        raise DatasetManifestError("Dataset manifest root must be a JSON object.")

    datasets = manifest.get("datasets")
    if not isinstance(datasets, list):
        raise DatasetManifestError("Dataset manifest must contain a 'datasets' array.")

    return manifest


def enabled_entries(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    entries = [x for x in manifest.get("datasets", []) if isinstance(x, dict) and x.get("enabled", True)]
    if not entries:
        raise DatasetManifestError("No enabled datasets are configured in the manifest.")

    ids = [str(x.get('id', '')).strip() for x in entries]
    missing_id = [i for i, value in enumerate(ids) if not value]
    if missing_id:
        raise DatasetManifestError("Every enabled dataset requires a unique non-empty 'id'.")
    if len(ids) != len(set(ids)):
        raise DatasetManifestError("Enabled dataset 'id' values must be unique.")

    return entries


def _safe_dataset_path(manifest_path: Path, relative_file: str) -> Path:
    base = manifest_path.resolve().parent
    candidate = (base / relative_file).resolve()
    try:
        candidate.relative_to(base)
    except ValueError as exc:
        raise DatasetManifestError(
            f"Dataset path must stay inside manifest data directory: {relative_file}"
        ) from exc
    return candidate


def read_manifest_dataset(entry: dict[str, Any], manifest_path: str | Path) -> pd.DataFrame:
    manifest_path = Path(manifest_path).resolve()
    relative_file = str(entry.get("file", "")).strip()
    if not relative_file:
        raise DatasetManifestError("Each enabled dataset requires a non-empty 'file'.")

    path = _safe_dataset_path(manifest_path, relative_file)
    if not path.exists():
        raise FileNotFoundError(f"Configured dataset does not exist: {path}")

    declared_type = str(entry.get("type", "")).lower().strip()
    suffix = path.suffix.lower()

    if declared_type in {"excel", "xlsx", "xls"} or suffix in {".xlsx", ".xls"}:
        sheet = entry.get("sheet", 0)
        df = pd.read_excel(path, sheet_name=sheet if sheet is not None else 0)
    elif declared_type == "csv" or suffix == ".csv":
        csv_options = entry.get("csv_options") or {}
        if not isinstance(csv_options, dict):
            raise DatasetManifestError("csv_options must be a JSON object when supplied.")
        df = pd.read_csv(path, **csv_options)
    else:
        raise DatasetManifestError(
            f"Unsupported dataset type for {path.name}. Use Excel (.xlsx/.xls) or CSV."
        )

    column_map = entry.get("column_map") or {}
    if not isinstance(column_map, dict):
        raise DatasetManifestError("column_map must be a JSON object when supplied.")
    if column_map:
        # JSON maps source column -> canonical column.
        df = df.rename(columns=column_map)

    defaults = entry.get("defaults") or {}
    if not isinstance(defaults, dict):
        raise DatasetManifestError("defaults must be a JSON object when supplied.")
    for column, value in defaults.items():
        if column not in df.columns:
            df[column] = value

    df["__dataset_id__"] = entry.get("id") or path.stem
    df["__dataset_name__"] = entry.get("name") or path.name
    df["__dataset_file__"] = relative_file
    return df


def load_all_manifest_datasets(manifest_path: str | Path) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    manifest_path = Path(manifest_path).resolve()
    manifest = load_manifest(manifest_path)
    entries = enabled_entries(manifest)

    frames: list[pd.DataFrame] = []
    report: list[dict[str, Any]] = []

    for entry in entries:
        df = read_manifest_dataset(entry, manifest_path)
        frames.append(df)
        report.append({
            "id": entry.get("id"),
            "name": entry.get("name"),
            "file": entry.get("file"),
            "rows": int(len(df)),
        })

    combined = pd.concat(frames, ignore_index=True, sort=False)
    return combined, report
