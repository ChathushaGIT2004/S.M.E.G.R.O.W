from __future__ import annotations

from pathlib import Path
import pandas as pd

from ml.core.dataset_registry import load_manifest, enabled_entries, read_manifest_dataset
from .config import DATASET_MANIFEST, REQUIRED_COLUMNS, CRISIS_GROUPS


def clean_event_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Temporal event dataset missing required columns: {missing}")

    df = df[REQUIRED_COLUMNS].copy()

    text_cols = [
        "event_id","event_name","event_group","event_type","recurrence_type",
        "expected_direction","affected_business_categories","source_name",
        "source_url","confidence","notes"
    ]
    for c in text_cols:
        df[c] = df[c].fillna("").astype(str).str.strip()

    for c in ["event_group","event_type","recurrence_type","expected_direction","confidence"]:
        df[c] = df[c].str.upper()

    df["start_date"] = pd.to_datetime(df["start_date"], errors="coerce")
    df["end_date"] = pd.to_datetime(df["end_date"], errors="coerce")
    df["source_published_date"] = pd.to_datetime(df["source_published_date"], errors="coerce")

    for c in ["is_public_holiday","is_school_related","is_religious","is_commercial","is_government_event"]:
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0).clip(0, 1).astype(int)

    df["pre_event_days"] = pd.to_numeric(df["pre_event_days"], errors="coerce").fillna(0).clip(lower=0).astype(int)
    df["post_event_days"] = pd.to_numeric(df["post_event_days"], errors="coerce").fillna(0).clip(lower=0).astype(int)
    df["default_intensity"] = pd.to_numeric(df["default_intensity"], errors="coerce").fillna(0.5).clip(0, 1).astype(float)

    df = df.dropna(subset=["start_date", "end_date"]).copy()
    if (df["end_date"] < df["start_date"]).any():
        raise ValueError("Invalid event date range found.")

    df["year"] = df["start_date"].dt.year.astype(int)
    df["month"] = df["start_date"].dt.month.astype(int)
    return df


def load_event_dataframe(path=None, sheet="Events"):
    """Backward-compatible single-file loader; manifest is preferred."""
    if path is None:
        combined, _ = load_events_from_manifest(DATASET_MANIFEST)
        return combined

    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Event workbook not found: {path}")
    raw = pd.read_excel(path, sheet_name=sheet, engine="openpyxl")
    cleaned = clean_event_dataframe(raw)
    if cleaned["event_id"].duplicated().any():
        raise ValueError("Duplicate event_id values found.")
    return cleaned.sort_values(["start_date", "end_date", "event_id"]).reset_index(drop=True)


def load_events_from_manifest(manifest_path=DATASET_MANIFEST):
    manifest_path = Path(manifest_path)
    manifest = load_manifest(manifest_path)
    entries = enabled_entries(manifest)

    frames = []
    source_report = []
    for entry in entries:
        raw = read_manifest_dataset(entry, manifest_path)
        cleaned = clean_event_dataframe(raw)
        frames.append(cleaned)
        source_report.append({
            "id": entry.get("id"),
            "name": entry.get("name"),
            "file": entry.get("file"),
            "rows_loaded": int(len(cleaned)),
            "date_start": cleaned["start_date"].min().date().isoformat() if len(cleaned) else None,
            "date_end": cleaned["end_date"].max().date().isoformat() if len(cleaned) else None,
        })

    events = pd.concat(frames, ignore_index=True, sort=False)
    if events["event_id"].duplicated().any():
        dupes = events.loc[events["event_id"].duplicated(keep=False), "event_id"].drop_duplicates().tolist()
        raise ValueError(
            "Duplicate event_id values found across enabled event datasets: " + ", ".join(dupes[:20])
        )

    events = events.sort_values(["start_date", "end_date", "event_id"]).reset_index(drop=True)
    return events, source_report


def split_event_dataframe(events):
    mask = events["event_group"].str.upper().isin(CRISIS_GROUPS)
    return (
        events.loc[~mask].copy().reset_index(drop=True),
        events.loc[mask].copy().reset_index(drop=True),
    )
