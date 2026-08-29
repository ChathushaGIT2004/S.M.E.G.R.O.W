from __future__ import annotations

import numpy as np
import pandas as pd

from ml.core.features import TEMPORAL_BASE


def _compact_temporal_features(context: pd.DataFrame) -> list[str]:
    """Use calendar/generic context plus event active/pre/post flags.

    Model 1 contains hundreds of audit/distance columns. Model 2 does not need
    every ``days_to_*`` / ``days_after_*`` field to learn a stable global
    category pattern. Keeping the compact set prevents the global trainer from
    exploding memory while preserving festival/event identity and windows.
    """
    cols: list[str] = []

    for col in TEMPORAL_BASE:
        if col in context.columns and pd.api.types.is_numeric_dtype(context[col]):
            cols.append(col)

    for col in context.columns:
        if not pd.api.types.is_numeric_dtype(context[col]):
            continue
        if col.startswith("is_pre_") or col.startswith("is_post_"):
            cols.append(col)
        elif col.startswith("is_") and col not in {"is_month_start", "is_month_end"}:
            cols.append(col)

    return sorted(set(cols))


def prepare_global_daily(df: pd.DataFrame, temporal_service):
    """Prepare multi-business global sales without manufacturing huge zero-day tables.

    The manual global datasets can be sparse samples from many independent
    businesses. We normalize each business against its previous observed sales
    days, then let Model 1 provide calendar/event context. Personalized models
    (5/6) still work on fully continuous selected-business daily histories.
    """
    g = (
        df.groupby(
            ["source_business_id", "business_category", "date"],
            as_index=False,
        )
        .agg(
            daily_revenue=("sales_revenue", "sum"),
            daily_quantity=("quantity_sold", "sum"),
        )
        .sort_values(["source_business_id", "business_category", "date"])
    )

    frames = []
    for (business_id, category), x in g.groupby(
        ["source_business_id", "business_category"]
    ):
        x = x.sort_values("date").copy()
        x["daily_revenue"] = pd.to_numeric(
            x["daily_revenue"], errors="coerce"
        ).fillna(0.0)
        x["daily_quantity"] = pd.to_numeric(
            x["daily_quantity"], errors="coerce"
        ).fillna(0.0)

        # Use prior observed business days only. This avoids treating absent
        # rows in externally generated/manual datasets as confirmed zero-sales
        # days, which would bias the global pattern model.
        baseline = (
            x["daily_revenue"]
            .shift(1)
            .rolling(28, min_periods=10)
            .median()
        )

        x["sales_factor"] = (
            x["daily_revenue"] / (baseline + 1e-6)
        ).replace([np.inf, -np.inf], np.nan).clip(0.05, 5.0)
        x.loc[baseline <= 0, "sales_factor"] = np.nan

        frames.append(x)

    daily = (
        pd.concat(frames, ignore_index=True)
        .dropna(subset=["sales_factor"])
        .sort_values("date")
        .reset_index(drop=True)
    )

    if daily.empty:
        raise ValueError("No model-ready global rows after sales normalization.")

    context = temporal_service.get_context(
        daily["date"].min(),
        daily["date"].max(),
    )
    numeric = _compact_temporal_features(context)
    context = context[["date"] + numeric].copy()

    out = daily.merge(
        context,
        on="date",
        how="left",
        validate="many_to_one",
    )

    return out, numeric
