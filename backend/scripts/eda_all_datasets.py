"""
SMEGROW - Automated Exploratory Data Analysis (EDA)
===================================================

Purpose
-------
Run one command to produce appendix-ready EDA for the tabular datasets used
by the SMEGROW machine-learning modules.

Recommended location
--------------------
backend/scripts/eda_all_datasets.py

Run
---
From the backend folder:

    python scripts/eda_all_datasets.py

Optional:
    python scripts/eda_all_datasets.py --root .
    python scripts/eda_all_datasets.py --input "app/ml/model2_global_sales/data/raw"
    python scripts/eda_all_datasets.py --input "path/to/file.csv"

Output
------
backend/eda_output/
    master_dataset_summary.csv
    APPENDIX_EDA_INDEX.md
    <dataset_name>/
        00_dataset_overview.csv
        01_missing_values.csv
        02_numeric_summary.csv
        03_categorical_summary.csv
        04_outlier_summary.csv
        05_correlation_matrix.csv
        06_date_summary.csv
        figures/
            missing_values.png
            correlation_heatmap.png
            numeric_distributions.png
            categorical_distributions.png
            time_distribution.png
            sales_revenue_over_time.png
            target_distributions.png

Notes
-----
- CSV, XLSX/XLS, and Parquet are supported.
- Excel workbooks are analysed sheet-by-sheet.
- Very large CSV files are sampled to keep EDA practical. The output clearly
  records whether sampling was used.
- No seaborn dependency is required.
"""

from __future__ import annotations

import argparse
import math
import re
import sys
import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional

import numpy as np
import pandas as pd

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

warnings.filterwarnings("ignore", category=UserWarning)


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

SUPPORTED_EXTENSIONS = {".csv", ".xlsx", ".xls", ".parquet"}

# Folders that commonly contain generated files rather than source datasets.
SKIP_PARTS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    "node_modules",
    "eda_output",
    "artifacts",
    "trained_models",
    "saved_models",
    "checkpoints",
}

# File-name fragments that usually indicate model artifacts/reports rather
# than datasets used for training/validation.
SKIP_FILE_FRAGMENTS = {
    "confusion_matrix",
    "classification_report",
    "metrics",
    "predictions",
    "forecast_output",
    "feature_importance",
}

MAX_CSV_ROWS = 300_000
PLOT_SAMPLE_ROWS = 50_000
MAX_NUMERIC_PLOTS = 8
MAX_CATEGORICAL_PLOTS = 8
MAX_CORRELATION_COLUMNS = 15
MAX_CATEGORY_LEVELS = 12

# These columns are especially useful for SMEGROW appendix figures.
IMPORTANT_CATEGORY_COLUMNS = [
    "business_category",
    "subcategory",
    "product_category",
    "sentiment",
    "event_type",
    "event_category",
    "expense_category",
    "primary_aspect",
    "complaint_category",
    "complaint_severity",
    "business_size",
    "sales_channel",
    "customer_type",
    "district",
    "rating",
]

IMPORTANT_NUMERIC_COLUMNS = [
    "sales_revenue",
    "quantity_sold",
    "unit_price",
    "transaction_count",
    "rating",
    "amount",
    "expense_amount",
    "total_amount",
]

DATE_NAME_HINTS = {
    "date",
    "event_date",
    "sale_date",
    "transaction_date",
    "created_at",
    "updated_at",
    "start_date",
    "end_date",
    "timestamp",
    "datetime",
}


@dataclass
class LoadedDataset:
    source_file: Path
    dataset_name: str
    dataframe: pd.DataFrame
    source_rows: Optional[int]
    sampled: bool
    sheet_name: Optional[str] = None


# ---------------------------------------------------------------------------
# Utility helpers
# ---------------------------------------------------------------------------

def safe_name(value: str) -> str:
    value = re.sub(r"[^A-Za-z0-9._-]+", "_", str(value)).strip("_")
    return value[:120] or "dataset"


def first_existing(columns: Iterable[str], candidates: Iterable[str]) -> Optional[str]:
    lower_map = {str(c).lower(): c for c in columns}
    for candidate in candidates:
        if candidate.lower() in lower_map:
            return lower_map[candidate.lower()]
    return None


def guess_model(path: Path) -> str:
    text = str(path).lower().replace("\\", "/")
    rules = [
        (("temporal_event", "model1", "event"), "Model 1 - Temporal/Event Context"),
        (("model2", "global_sales"), "Model 2 - Global Sales"),
        (("model3", "peer", "similar_business"), "Model 3 - Similar Business"),
        (("model4", "similar_product"), "Model 4 - Similar Product"),
        (("model5", "long_term"), "Model 5 - Business Long-Term"),
        (("model6", "short_term"), "Model 6 - Business Short-Term"),
        (("feedback", "sentiment", "review"), "Feedback Sentiment Model"),
        (("expense", "classification"), "Expense Classification Model"),
    ]
    for keys, label in rules:
        if any(k in text for k in keys):
            return label
    return "SMEGROW ML Dataset"


def should_skip(path: Path) -> bool:
    lower_parts = {p.lower() for p in path.parts}
    if lower_parts & SKIP_PARTS:
        return True

    name = path.name.lower()
    if any(fragment in name for fragment in SKIP_FILE_FRAGMENTS):
        return True

    # Ignore temporary Excel lock files.
    if name.startswith("~$"):
        return True

    return False


def discover_datasets(root: Path) -> list[Path]:
    """
    Discover likely dataset files under the backend/project root.
    Preference is given to files inside data/dataset directories, but all
    supported tabular files are considered unless clearly generated artifacts.
    """
    files: list[Path] = []
    for ext in SUPPORTED_EXTENSIONS:
        for path in root.rglob(f"*{ext}"):
            if path.is_file() and not should_skip(path):
                files.append(path)

    # Prefer data-ish paths first in the report.
    def priority(p: Path):
        text = str(p).lower().replace("\\", "/")
        data_score = 0 if any(x in text for x in ("/data/", "/dataset", "/raw/", "/processed/")) else 1
        return (data_score, str(p).lower())

    return sorted(set(files), key=priority)


def count_csv_rows(path: Path) -> Optional[int]:
    try:
        with path.open("rb") as f:
            # subtract header
            return max(sum(1 for _ in f) - 1, 0)
    except Exception:
        return None


def read_csv_robust(path: Path, nrows: Optional[int] = None) -> pd.DataFrame:
    attempts = [
        {"encoding": "utf-8"},
        {"encoding": "utf-8-sig"},
        {"encoding": "latin1"},
    ]
    last_error = None
    for opts in attempts:
        try:
            return pd.read_csv(path, nrows=nrows, low_memory=False, **opts)
        except Exception as exc:
            last_error = exc
    raise last_error


def load_path(path: Path) -> list[LoadedDataset]:
    suffix = path.suffix.lower()
    datasets: list[LoadedDataset] = []

    if suffix == ".csv":
        source_rows = count_csv_rows(path)
        sampled = bool(source_rows is not None and source_rows > MAX_CSV_ROWS)
        nrows = MAX_CSV_ROWS if sampled else None
        df = read_csv_robust(path, nrows=nrows)
        datasets.append(
            LoadedDataset(
                source_file=path,
                dataset_name=path.stem,
                dataframe=df,
                source_rows=source_rows if source_rows is not None else len(df),
                sampled=sampled,
            )
        )

    elif suffix in {".xlsx", ".xls"}:
        book = pd.ExcelFile(path)
        for sheet in book.sheet_names:
            try:
                df = pd.read_excel(path, sheet_name=sheet)
            except Exception as exc:
                print(f"  [WARN] Could not read sheet '{sheet}': {exc}")
                continue
            datasets.append(
                LoadedDataset(
                    source_file=path,
                    dataset_name=f"{path.stem}__{sheet}",
                    dataframe=df,
                    source_rows=len(df),
                    sampled=False,
                    sheet_name=sheet,
                )
            )

    elif suffix == ".parquet":
        df = pd.read_parquet(path)
        sampled = len(df) > MAX_CSV_ROWS
        if sampled:
            df = df.sample(MAX_CSV_ROWS, random_state=42)
        datasets.append(
            LoadedDataset(
                source_file=path,
                dataset_name=path.stem,
                dataframe=df,
                source_rows=len(df) if not sampled else None,
                sampled=sampled,
            )
        )

    return datasets


def normalise_blank_strings(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    object_cols = out.select_dtypes(include=["object", "string"]).columns
    for col in object_cols:
        out[col] = out[col].replace(r"^\s*$", np.nan, regex=True)
    return out


def detect_date_columns(df: pd.DataFrame) -> dict[str, pd.Series]:
    detected: dict[str, pd.Series] = {}

    for col in df.columns:
        series = df[col]
        lower = str(col).lower()

        if pd.api.types.is_datetime64_any_dtype(series):
            detected[col] = pd.to_datetime(series, errors="coerce")
            continue

        name_looks_like_date = (
            lower in DATE_NAME_HINTS
            or lower.endswith("_date")
            or lower.endswith("_at")
            or "timestamp" in lower
        )
        if not name_looks_like_date:
            continue

        parsed = pd.to_datetime(series, errors="coerce", dayfirst=False)
        valid_ratio = parsed.notna().mean() if len(parsed) else 0
        if valid_ratio >= 0.50:
            detected[col] = parsed

    return detected


def select_plot_numeric_columns(df: pd.DataFrame) -> list[str]:
    numeric = list(df.select_dtypes(include=np.number).columns)
    ordered = []
    for c in IMPORTANT_NUMERIC_COLUMNS:
        found = first_existing(numeric, [c])
        if found is not None and found not in ordered:
            ordered.append(found)

    # Add high-variance columns after priority columns.
    remaining = [c for c in numeric if c not in ordered and df[c].nunique(dropna=True) > 1]
    remaining = sorted(
        remaining,
        key=lambda c: float(pd.to_numeric(df[c], errors="coerce").std(skipna=True) or 0),
        reverse=True,
    )
    return (ordered + remaining)[:MAX_NUMERIC_PLOTS]


def select_plot_categorical_columns(df: pd.DataFrame) -> list[str]:
    candidates = list(df.select_dtypes(include=["object", "category", "bool", "string"]).columns)

    ordered = []
    for c in IMPORTANT_CATEGORY_COLUMNS:
        found = first_existing(df.columns, [c])
        if found is not None and found not in ordered:
            ordered.append(found)

    useful = []
    for c in candidates:
        nunique = df[c].nunique(dropna=True)
        if 2 <= nunique <= 50 and c not in ordered:
            useful.append(c)

    useful = sorted(useful, key=lambda c: df[c].nunique(dropna=True))
    return (ordered + useful)[:MAX_CATEGORICAL_PLOTS]


def save_csv(df: pd.DataFrame, path: Path):
    if df is None or df.empty:
        # Still create the file so it is clear the analysis ran.
        pd.DataFrame({"note": ["No applicable columns/records"]}).to_csv(path, index=False)
    else:
        df.to_csv(path, index=False)


def sample_for_plot(df: pd.DataFrame) -> pd.DataFrame:
    if len(df) <= PLOT_SAMPLE_ROWS:
        return df
    return df.sample(PLOT_SAMPLE_ROWS, random_state=42)


# ---------------------------------------------------------------------------
# EDA tables
# ---------------------------------------------------------------------------

def build_overview(ds: LoadedDataset, df: pd.DataFrame) -> pd.DataFrame:
    missing_cells = int(df.isna().sum().sum())
    total_cells = int(df.shape[0] * df.shape[1])
    duplicate_rows = int(df.duplicated().sum()) if len(df) else 0

    info = [
        ("dataset_name", ds.dataset_name),
        ("model_guess", guess_model(ds.source_file)),
        ("source_file", str(ds.source_file)),
        ("sheet_name", ds.sheet_name or ""),
        ("source_rows", ds.source_rows if ds.source_rows is not None else ""),
        ("analysed_rows", len(df)),
        ("columns", df.shape[1]),
        ("sampled_for_eda", ds.sampled),
        ("missing_cells", missing_cells),
        ("missing_percent", round((missing_cells / total_cells * 100), 4) if total_cells else 0),
        ("duplicate_rows", duplicate_rows),
        ("duplicate_percent", round((duplicate_rows / len(df) * 100), 4) if len(df) else 0),
        ("numeric_columns", len(df.select_dtypes(include=np.number).columns)),
        ("categorical_columns", len(df.select_dtypes(include=["object", "category", "string", "bool"]).columns)),
    ]
    return pd.DataFrame(info, columns=["metric", "value"])


def build_missing_summary(df: pd.DataFrame) -> pd.DataFrame:
    result = pd.DataFrame({
        "column": df.columns.astype(str),
        "dtype": [str(df[c].dtype) for c in df.columns],
        "non_null_count": [int(df[c].notna().sum()) for c in df.columns],
        "missing_count": [int(df[c].isna().sum()) for c in df.columns],
        "missing_percent": [
            round(float(df[c].isna().mean() * 100), 4) if len(df) else 0
            for c in df.columns
        ],
        "unique_count": [int(df[c].nunique(dropna=True)) for c in df.columns],
    })
    return result.sort_values(["missing_percent", "column"], ascending=[False, True])


def build_numeric_summary(df: pd.DataFrame) -> pd.DataFrame:
    num = df.select_dtypes(include=np.number)
    if num.empty:
        return pd.DataFrame()

    rows = []
    for c in num.columns:
        s = pd.to_numeric(num[c], errors="coerce")
        rows.append({
            "column": c,
            "count": int(s.count()),
            "missing": int(s.isna().sum()),
            "mean": s.mean(),
            "std": s.std(),
            "min": s.min(),
            "q1_25%": s.quantile(0.25),
            "median_50%": s.median(),
            "q3_75%": s.quantile(0.75),
            "max": s.max(),
            "skewness": s.skew(),
        })
    return pd.DataFrame(rows)


def build_categorical_summary(df: pd.DataFrame) -> pd.DataFrame:
    cat_cols = list(df.select_dtypes(include=["object", "category", "string", "bool"]).columns)
    rows = []
    for c in cat_cols:
        s = df[c].dropna().astype(str)
        counts = s.value_counts()
        top_value = counts.index[0] if len(counts) else ""
        top_count = int(counts.iloc[0]) if len(counts) else 0
        rows.append({
            "column": c,
            "count": int(s.count()),
            "missing": int(df[c].isna().sum()),
            "unique_count": int(s.nunique()),
            "top_value": top_value,
            "top_count": top_count,
            "top_percent": round(top_count / len(s) * 100, 4) if len(s) else 0,
        })
    return pd.DataFrame(rows)


def build_outlier_summary(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for c in df.select_dtypes(include=np.number).columns:
        s = pd.to_numeric(df[c], errors="coerce").dropna()
        if s.empty:
            continue
        q1 = s.quantile(0.25)
        q3 = s.quantile(0.75)
        iqr = q3 - q1
        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr
        count = int(((s < lower) | (s > upper)).sum())
        rows.append({
            "column": c,
            "q1": q1,
            "q3": q3,
            "iqr": iqr,
            "lower_bound": lower,
            "upper_bound": upper,
            "outlier_count": count,
            "outlier_percent": round(count / len(s) * 100, 4) if len(s) else 0,
        })
    return pd.DataFrame(rows)


def build_date_summary(date_cols: dict[str, pd.Series]) -> pd.DataFrame:
    rows = []
    for c, s in date_cols.items():
        valid = s.dropna()
        if valid.empty:
            continue
        rows.append({
            "column": c,
            "valid_date_count": int(valid.count()),
            "invalid_or_missing_count": int(s.isna().sum()),
            "min_date": valid.min(),
            "max_date": valid.max(),
            "unique_dates": int(valid.dt.date.nunique()),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Appendix-ready plots
# ---------------------------------------------------------------------------

def plot_missing_values(df: pd.DataFrame, figures_dir: Path):
    missing = (df.isna().mean() * 100).sort_values(ascending=False)
    missing = missing[missing > 0].head(20)
    if missing.empty:
        return

    fig, ax = plt.subplots(figsize=(10, max(4, len(missing) * 0.35)))
    ax.barh(missing.index.astype(str)[::-1], missing.values[::-1])
    ax.set_xlabel("Missing values (%)")
    ax.set_title("Missing Values by Column")
    ax.grid(axis="x", alpha=0.2)
    fig.tight_layout()
    fig.savefig(figures_dir / "missing_values.png", dpi=220, bbox_inches="tight")
    plt.close(fig)


def plot_numeric_distributions(df: pd.DataFrame, figures_dir: Path):
    cols = select_plot_numeric_columns(df)
    if not cols:
        return

    plot_df = sample_for_plot(df)
    ncols = 2
    nrows = math.ceil(len(cols) / ncols)
    fig, axes = plt.subplots(nrows, ncols, figsize=(12, 4 * nrows))
    axes = np.atleast_1d(axes).flatten()

    for ax, c in zip(axes, cols):
        values = pd.to_numeric(plot_df[c], errors="coerce").dropna()
        if len(values):
            ax.hist(values, bins=30, edgecolor="white")
        ax.set_title(str(c))
        ax.set_xlabel("Value")
        ax.set_ylabel("Frequency")
        ax.grid(axis="y", alpha=0.2)

    for ax in axes[len(cols):]:
        ax.axis("off")

    fig.suptitle("Numeric Feature Distributions", fontsize=14)
    fig.tight_layout()
    fig.savefig(figures_dir / "numeric_distributions.png", dpi=220, bbox_inches="tight")
    plt.close(fig)


def plot_categorical_distributions(df: pd.DataFrame, figures_dir: Path):
    cols = select_plot_categorical_columns(df)
    if not cols:
        return

    ncols = 2
    nrows = math.ceil(len(cols) / ncols)
    fig, axes = plt.subplots(nrows, ncols, figsize=(13, 4.2 * nrows))
    axes = np.atleast_1d(axes).flatten()

    for ax, c in zip(axes, cols):
        counts = (
            df[c]
            .fillna("<MISSING>")
            .astype(str)
            .value_counts()
            .head(MAX_CATEGORY_LEVELS)
            .sort_values()
        )
        ax.barh(counts.index, counts.values)
        ax.set_title(str(c))
        ax.set_xlabel("Records")
        ax.tick_params(axis="y", labelsize=8)
        ax.grid(axis="x", alpha=0.2)

    for ax in axes[len(cols):]:
        ax.axis("off")

    fig.suptitle("Categorical Feature Distributions", fontsize=14)
    fig.tight_layout()
    fig.savefig(figures_dir / "categorical_distributions.png", dpi=220, bbox_inches="tight")
    plt.close(fig)


def plot_correlation(df: pd.DataFrame, figures_dir: Path) -> pd.DataFrame:
    num = df.select_dtypes(include=np.number).copy()
    if num.shape[1] < 2:
        return pd.DataFrame()

    # Remove identifier-like numeric columns and constants.
    useful = []
    for c in num.columns:
        lower = str(c).lower()
        if lower.endswith("_id") or lower == "id" or num[c].nunique(dropna=True) <= 1:
            continue
        useful.append(c)

    if len(useful) < 2:
        return pd.DataFrame()

    # Prioritise SMEGROW-relevant numeric columns, then variance.
    priority = []
    for wanted in IMPORTANT_NUMERIC_COLUMNS:
        found = first_existing(useful, [wanted])
        if found is not None and found not in priority:
            priority.append(found)
    remainder = [c for c in useful if c not in priority]
    remainder = sorted(
        remainder,
        key=lambda c: float(pd.to_numeric(num[c], errors="coerce").std(skipna=True) or 0),
        reverse=True,
    )
    selected = (priority + remainder)[:MAX_CORRELATION_COLUMNS]
    corr = num[selected].corr(numeric_only=True)

    if corr.shape[0] < 2:
        return corr

    fig, ax = plt.subplots(figsize=(max(7, len(selected) * 0.65), max(6, len(selected) * 0.6)))
    image = ax.imshow(corr.values, vmin=-1, vmax=1, cmap="coolwarm")
    ax.set_xticks(range(len(selected)))
    ax.set_yticks(range(len(selected)))
    ax.set_xticklabels(selected, rotation=45, ha="right", fontsize=8)
    ax.set_yticklabels(selected, fontsize=8)

    if len(selected) <= 10:
        for i in range(len(selected)):
            for j in range(len(selected)):
                value = corr.iloc[i, j]
                if pd.notna(value):
                    ax.text(j, i, f"{value:.2f}", ha="center", va="center", fontsize=7)

    ax.set_title("Correlation Matrix")
    fig.colorbar(image, ax=ax, fraction=0.046, pad=0.04, label="Correlation")
    fig.tight_layout()
    fig.savefig(figures_dir / "correlation_heatmap.png", dpi=220, bbox_inches="tight")
    plt.close(fig)
    return corr


def plot_time_distribution(df: pd.DataFrame, date_cols: dict[str, pd.Series], figures_dir: Path):
    if not date_cols:
        return

    # Use the first detected date column.
    date_col, dates = next(iter(date_cols.items()))
    valid = dates.dropna()
    if valid.empty:
        return

    monthly = valid.dt.to_period("M").value_counts().sort_index()
    if monthly.empty:
        return

    fig, ax = plt.subplots(figsize=(12, 5))
    ax.plot(monthly.index.astype(str), monthly.values, marker="o", markersize=2)
    ax.set_title(f"Records Over Time ({date_col})")
    ax.set_xlabel("Month")
    ax.set_ylabel("Number of Records")
    tick_step = max(1, len(monthly) // 12)
    tick_pos = np.arange(0, len(monthly), tick_step)
    ax.set_xticks(tick_pos)
    ax.set_xticklabels(monthly.index.astype(str)[tick_pos], rotation=45, ha="right")
    ax.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(figures_dir / "time_distribution.png", dpi=220, bbox_inches="tight")
    plt.close(fig)


def plot_sales_over_time(df: pd.DataFrame, date_cols: dict[str, pd.Series], figures_dir: Path):
    revenue_col = first_existing(
        df.columns,
        ["sales_revenue", "revenue", "sales", "total_amount", "amount"],
    )
    if revenue_col is None or not date_cols:
        return

    date_col, dates = next(iter(date_cols.items()))
    values = pd.to_numeric(df[revenue_col], errors="coerce")
    temp = pd.DataFrame({"date": dates, "value": values}).dropna()
    if temp.empty:
        return

    temp["month"] = temp["date"].dt.to_period("M").astype(str)
    monthly = temp.groupby("month", as_index=False)["value"].sum()
    if len(monthly) < 2:
        return

    fig, ax = plt.subplots(figsize=(12, 5))
    ax.plot(monthly["month"], monthly["value"], marker="o", markersize=2)
    ax.set_title(f"{revenue_col} Over Time")
    ax.set_xlabel("Month")
    ax.set_ylabel(revenue_col)
    tick_step = max(1, len(monthly) // 12)
    tick_pos = np.arange(0, len(monthly), tick_step)
    ax.set_xticks(tick_pos)
    ax.set_xticklabels(monthly["month"].iloc[tick_pos], rotation=45, ha="right")
    ax.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(figures_dir / "sales_revenue_over_time.png", dpi=220, bbox_inches="tight")
    plt.close(fig)


def plot_target_distributions(df: pd.DataFrame, figures_dir: Path):
    likely_targets = [
        "sentiment",
        "expense_category",
        "business_category",
        "event_type",
        "event_category",
        "rating",
        "is_complaint",
        "is_suggestion",
    ]
    selected = []
    for wanted in likely_targets:
        found = first_existing(df.columns, [wanted])
        if found is not None and found not in selected:
            nunique = df[found].nunique(dropna=True)
            if 2 <= nunique <= 50:
                selected.append(found)

    selected = selected[:6]
    if not selected:
        return

    ncols = 2
    nrows = math.ceil(len(selected) / ncols)
    fig, axes = plt.subplots(nrows, ncols, figsize=(12, 4 * nrows))
    axes = np.atleast_1d(axes).flatten()

    for ax, c in zip(axes, selected):
        counts = df[c].fillna("<MISSING>").astype(str).value_counts().head(15).sort_values()
        ax.barh(counts.index, counts.values)
        ax.set_title(f"Distribution: {c}")
        ax.set_xlabel("Records")
        ax.tick_params(axis="y", labelsize=8)
        ax.grid(axis="x", alpha=0.2)

    for ax in axes[len(selected):]:
        ax.axis("off")

    fig.tight_layout()
    fig.savefig(figures_dir / "target_distributions.png", dpi=220, bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Per-dataset analysis
# ---------------------------------------------------------------------------

def analyse_dataset(ds: LoadedDataset, output_root: Path) -> dict:
    df = normalise_blank_strings(ds.dataframe)
    dataset_dir = output_root / safe_name(ds.dataset_name)
    figures_dir = dataset_dir / "figures"
    figures_dir.mkdir(parents=True, exist_ok=True)

    overview = build_overview(ds, df)
    missing = build_missing_summary(df)
    numeric = build_numeric_summary(df)
    categorical = build_categorical_summary(df)
    outliers = build_outlier_summary(df)
    date_cols = detect_date_columns(df)
    date_summary = build_date_summary(date_cols)

    save_csv(overview, dataset_dir / "00_dataset_overview.csv")
    save_csv(missing, dataset_dir / "01_missing_values.csv")
    save_csv(numeric, dataset_dir / "02_numeric_summary.csv")
    save_csv(categorical, dataset_dir / "03_categorical_summary.csv")
    save_csv(outliers, dataset_dir / "04_outlier_summary.csv")
    save_csv(date_summary, dataset_dir / "06_date_summary.csv")

    plot_missing_values(df, figures_dir)
    plot_numeric_distributions(df, figures_dir)
    plot_categorical_distributions(df, figures_dir)
    corr = plot_correlation(df, figures_dir)
    save_csv(corr.reset_index().rename(columns={"index": "column"}), dataset_dir / "05_correlation_matrix.csv")
    plot_time_distribution(df, date_cols, figures_dir)
    plot_sales_over_time(df, date_cols, figures_dir)
    plot_target_distributions(df, figures_dir)

    missing_cells = int(df.isna().sum().sum())
    total_cells = int(df.shape[0] * df.shape[1])
    duplicate_rows = int(df.duplicated().sum()) if len(df) else 0

    date_min = ""
    date_max = ""
    if date_cols:
        all_mins = [s.min() for s in date_cols.values() if s.notna().any()]
        all_maxs = [s.max() for s in date_cols.values() if s.notna().any()]
        if all_mins:
            date_min = str(min(all_mins))
            date_max = str(max(all_maxs))

    return {
        "model": guess_model(ds.source_file),
        "dataset": ds.dataset_name,
        "source_file": str(ds.source_file),
        "sheet": ds.sheet_name or "",
        "source_rows": ds.source_rows if ds.source_rows is not None else "",
        "analysed_rows": len(df),
        "columns": df.shape[1],
        "sampled": ds.sampled,
        "missing_cells": missing_cells,
        "missing_percent": round(missing_cells / total_cells * 100, 4) if total_cells else 0,
        "duplicate_rows": duplicate_rows,
        "duplicate_percent": round(duplicate_rows / len(df) * 100, 4) if len(df) else 0,
        "date_min": date_min,
        "date_max": date_max,
        "output_folder": str(dataset_dir),
    }


def build_markdown_index(master: pd.DataFrame, output_root: Path):
    lines = [
        "# SMEGROW EDA Appendix Index",
        "",
        "This folder contains exploratory data analysis outputs for the datasets used by the SMEGROW machine-learning modules.",
        "",
        "## Suggested appendix evidence",
        "",
        "For each important model dataset, include:",
        "",
        "1. Dataset overview / dimensions.",
        "2. Missing-value summary.",
        "3. Distribution of the main target or category.",
        "4. Numeric distributions and/or correlation matrix where relevant.",
        "5. Time-series coverage/trend for date-based sales or event datasets.",
        "",
        "## Analysed datasets",
        "",
    ]

    for _, row in master.iterrows():
        lines.extend([
            f"### {row['dataset']}",
            "",
            f"- **Model:** {row['model']}",
            f"- **Rows analysed:** {row['analysed_rows']}",
            f"- **Columns:** {row['columns']}",
            f"- **Missing values:** {row['missing_percent']}%",
            f"- **Duplicate rows:** {row['duplicate_rows']}",
            f"- **Sampled:** {row['sampled']}",
            f"- **Output folder:** `{row['output_folder']}`",
            "",
        ])

    lines.extend([
        "## Appendix wording example",
        "",
        "“Exploratory Data Analysis (EDA) was performed before model training to evaluate dataset structure, completeness, distributions, potential outliers, class balance, temporal coverage, and relationships between numeric variables. The resulting summaries and visualisations were used to identify data-quality issues and to support preprocessing and model-selection decisions.”",
        "",
        "> Note: If a very large CSV was sampled, state the analysed row count shown in the generated overview table.",
        "",
    ])

    (output_root / "APPENDIX_EDA_INDEX.md").write_text("\n".join(lines), encoding="utf-8")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def resolve_root(cli_root: Optional[str]) -> Path:
    if cli_root:
        return Path(cli_root).expanduser().resolve()

    # If this file is in backend/scripts/, this resolves to backend/.
    script_path = Path(__file__).resolve()
    if script_path.parent.name.lower() == "scripts":
        return script_path.parent.parent
    return Path.cwd().resolve()


def main():
    parser = argparse.ArgumentParser(
        description="Generate appendix-ready EDA for SMEGROW ML datasets."
    )
    parser.add_argument(
        "--root",
        help="Backend/project root. Default: auto-detect from script location.",
    )
    parser.add_argument(
        "--input",
        help="Optional single dataset file or folder. If omitted, the project root is scanned.",
    )
    parser.add_argument(
        "--output",
        help="Output folder. Default: <root>/eda_output",
    )
    args = parser.parse_args()

    root = resolve_root(args.root)
    output_root = Path(args.output).expanduser().resolve() if args.output else root / "eda_output"
    output_root.mkdir(parents=True, exist_ok=True)

    if args.input:
        input_path = Path(args.input).expanduser()
        if not input_path.is_absolute():
            input_path = (root / input_path).resolve()

        if not input_path.exists():
            print(f"[ERROR] Input path does not exist: {input_path}")
            sys.exit(1)

        if input_path.is_file():
            paths = [input_path] if input_path.suffix.lower() in SUPPORTED_EXTENSIONS else []
        else:
            paths = discover_datasets(input_path)
    else:
        paths = discover_datasets(root)

    # Never analyse files from the output folder itself.
    paths = [
        p for p in paths
        if output_root.resolve() not in p.resolve().parents
    ]

    if not paths:
        print("[ERROR] No CSV, Excel, or Parquet datasets were found.")
        print("Use --input to point to a dataset file or data folder.")
        sys.exit(1)

    print("=" * 72)
    print("SMEGROW AUTOMATED EDA")
    print("=" * 72)
    print(f"Project root : {root}")
    print(f"Output folder: {output_root}")
    print(f"Files found  : {len(paths)}")
    print()

    master_rows = []
    failed = []

    for file_index, path in enumerate(paths, start=1):
        print(f"[{file_index}/{len(paths)}] {path}")
        try:
            loaded = load_path(path)
            if not loaded:
                print("  [SKIP] No readable tabular data.")
                continue

            for ds in loaded:
                if ds.dataframe.empty and ds.dataframe.shape[1] == 0:
                    print(f"  [SKIP] Empty dataset: {ds.dataset_name}")
                    continue

                print(
                    f"  Analysing: {ds.dataset_name} "
                    f"({len(ds.dataframe):,} rows x {ds.dataframe.shape[1]} columns)"
                )
                master_rows.append(analyse_dataset(ds, output_root))
                print("  [OK] EDA generated")

        except Exception as exc:
            failed.append({"file": str(path), "error": str(exc)})
            print(f"  [ERROR] {exc}")

    master = pd.DataFrame(master_rows)
    if not master.empty:
        master.to_csv(output_root / "master_dataset_summary.csv", index=False)
        build_markdown_index(master, output_root)

    if failed:
        pd.DataFrame(failed).to_csv(output_root / "failed_files.csv", index=False)

    print()
    print("=" * 72)
    print(f"Completed datasets: {len(master_rows)}")
    print(f"Failed files      : {len(failed)}")
    print(f"EDA saved to      : {output_root}")
    print("=" * 72)

    if master.empty:
        sys.exit(1)


if __name__ == "__main__":
    main()
