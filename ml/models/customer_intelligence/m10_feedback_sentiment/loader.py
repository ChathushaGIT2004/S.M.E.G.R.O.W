from __future__ import annotations
from sklearn.svm import LinearSVC

import json
from pathlib import Path
from typing import Dict, List, Tuple

import pandas as pd

from .config import DATA_DIR, MANIFEST

VALID_SENTIMENTS = {"NEGATIVE", "NEUTRAL", "POSITIVE"}


def _rating_to_sentiment(value) -> str | None:
    if pd.isna(value):
        return None
    try:
        rating = float(value)
    except (TypeError, ValueError):
        return None

    if rating <= 2:
        return "NEGATIVE"
    if rating < 4:
        return "NEUTRAL"
    return "POSITIVE"


def _normalize_sentiment(value) -> str | None:
    if pd.isna(value):
        return None

    s = str(value).strip().upper()

    aliases = {
        "NEG": "NEGATIVE",
        "NEGATIVE": "NEGATIVE",
        "0": "NEGATIVE",
        "NEU": "NEUTRAL",
        "NEUTRAL": "NEUTRAL",
        "1": "NEUTRAL",
        "POS": "POSITIVE",
        "POSITIVE": "POSITIVE",
        "2": "POSITIVE",
    }
    return aliases.get(s, s if s in VALID_SENTIMENTS else None)


def _read_dataset(path: Path, fmt: str) -> pd.DataFrame:
    fmt = fmt.lower().strip()
    if fmt == "csv":
        return pd.read_csv(path)
    if fmt in {"xlsx", "xls"}:
        return pd.read_excel(path)
    raise ValueError(f"Unsupported dataset format: {fmt}")


def _validate_columns(df: pd.DataFrame, entry: Dict) -> None:
    required = [entry["review_column"]]

    sentiment_source = entry.get("sentiment_source", "rating")
    if sentiment_source == "rating":
        required.append(entry["rating_column"])
    elif sentiment_source == "label":
        required.append(entry["sentiment_column"])
    else:
        raise ValueError(
            f"Dataset {entry.get('id')} has unsupported sentiment_source "
            f"{sentiment_source!r}"
        )

    missing = [col for col in required if col not in df.columns]
    if missing:
        raise ValueError(
            f"Dataset {entry.get('id')} is missing columns: {missing}. "
            f"Available columns: {list(df.columns)}"
        )


def _normalize_dataset(df: pd.DataFrame, entry: Dict) -> pd.DataFrame:
    _validate_columns(df, entry)

    out = pd.DataFrame()
    out["review"] = df[entry["review_column"]].astype("string")

    sentiment_source = entry.get("sentiment_source", "rating")
    if sentiment_source == "rating":
        out["rating"] = pd.to_numeric(
            df[entry["rating_column"]], errors="coerce"
        )
        out["sentiment"] = out["rating"].map(_rating_to_sentiment)
    else:
        out["rating"] = pd.NA
        out["sentiment"] = df[entry["sentiment_column"]].map(
            _normalize_sentiment
        )

    product_col = entry.get("product_column")
    if product_col and product_col in df.columns:
        out["product_name"] = df[product_col].astype("string")
    else:
        out["product_name"] = pd.NA

    out["source"] = entry["id"]
    out["source_type"] = entry.get("source_type", "UNKNOWN")

    # Basic cleaning.
    out["review"] = (
        out["review"]
        .fillna("")
        .astype(str)
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
    )

    out = out[out["review"].str.len() > 0]
    out = out[out["sentiment"].isin(VALID_SENTIMENTS)]

    if entry.get("drop_exact_duplicate_reviews", True):
        out = out.drop_duplicates(subset=["review"], keep="first")

    # Optional per-source cap, while preserving class diversity.
    max_per_class = entry.get("max_per_class")
    if max_per_class:
        sampled = []
        for label, part in out.groupby("sentiment", group_keys=False):
            if len(part) > int(max_per_class):
                part = part.sample(
                    n=int(max_per_class),
                    random_state=42,
                )
            sampled.append(part)
        out = pd.concat(sampled, ignore_index=True)

    return out.reset_index(drop=True)


def _balance(df: pd.DataFrame, manifest: Dict) -> pd.DataFrame:
    cfg = manifest.get("balancing", {})
    if not cfg.get("enabled", False):
        return df

    strategy = cfg.get("strategy", "downsample_to_smallest_class")
    random_state = int(cfg.get("random_state", 42))
    max_rows_per_class = cfg.get("max_rows_per_class")

    counts = df["sentiment"].value_counts()
    missing = VALID_SENTIMENTS - set(counts.index)
    if missing:
        raise ValueError(
            f"Cannot balance sentiment dataset because classes are missing: "
            f"{sorted(missing)}"
        )

    if strategy != "downsample_to_smallest_class":
        raise ValueError(f"Unsupported balancing strategy: {strategy}")

    target = int(counts.min())
    if max_rows_per_class:
        target = min(target, int(max_rows_per_class))

    balanced = []
    for label in ("NEGATIVE", "NEUTRAL", "POSITIVE"):
        part = df[df["sentiment"] == label]
        if len(part) > target:
            part = part.sample(n=target, random_state=random_state)
        balanced.append(part)

    return (
        pd.concat(balanced, ignore_index=True)
        .sample(frac=1.0, random_state=random_state)
        .reset_index(drop=True)
    )


def load_sentiment_training(
    manifest_path: Path = MANIFEST,
) -> Tuple[pd.DataFrame, List[Dict]]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = [
        e for e in manifest.get("datasets", [])
        if bool(e.get("enabled", False))
    ]

    if not entries:
        raise ValueError(
            "No enabled datasets are configured in the manifest."
        )

    all_frames = []
    sources = []

    for entry in entries:
        path = manifest_path.parent / entry["path"]
        if not path.exists():
            raise FileNotFoundError(
                f"Configured dataset does not exist: {path}"
            )

        raw = _read_dataset(path, entry.get("format", "csv"))
        normalized = _normalize_dataset(raw, entry)

        class_counts = (
            normalized["sentiment"]
            .value_counts()
            .to_dict()
        )

        sources.append(
            {
                "id": entry["id"],
                "path": str(path),
                "raw_rows": int(len(raw)),
                "usable_rows": int(len(normalized)),
                "class_counts": {
                    str(k): int(v) for k, v in class_counts.items()
                },
            }
        )
        all_frames.append(normalized)

    combined = pd.concat(all_frames, ignore_index=True)

    # Remove duplicates across sources, not only within each source.
    before = len(combined)
    combined = combined.drop_duplicates(
        subset=["review"],
        keep="first",
    ).reset_index(drop=True)
    cross_source_duplicates_removed = before - len(combined)

    combined = _balance(combined, manifest)

    final_counts = {
        str(k): int(v)
        for k, v in combined["sentiment"].value_counts().to_dict().items()
    }

    sources.append(
        {
            "combined_rows_before_balance": int(before),
            "cross_source_duplicates_removed": int(
                cross_source_duplicates_removed
            ),
            "final_training_rows": int(len(combined)),
            "final_class_counts": final_counts,
        }
    )

    return combined, sources
