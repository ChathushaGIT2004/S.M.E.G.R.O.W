from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from ml.core.artifacts import save_bundle, save_json
from ml.core.metrics import mae, quality_from_wape, rmse, wape

from .config import *
from .features import prepare_global_daily


class GlobalSalesTrainer:
    """Train Model 2 with bounded-memory chronological model selection."""

    def __init__(self, temporal_service):
        self.temporal_service = temporal_service

    def train_dataframe(self, df):
        frame, numeric = prepare_global_daily(df, self.temporal_service)
        if len(frame) < 500:
            raise ValueError(
                f"Global dataset too small after preparation: {len(frame)} rows. "
                "Use multiple businesses/categories and longer history."
            )

        categorical = ["business_category"]
        features = categorical + numeric

        dates = sorted(frame["date"].dropna().unique())
        cutoff = dates[
            max(0, min(len(dates) - 2, int(len(dates) * 0.80) - 1))
        ]
        train = frame[frame["date"] <= cutoff].copy()
        valid = frame[frame["date"] > cutoff].copy()

        if len(train) < 100 or len(valid) < 30:
            raise ValueError(
                "Not enough chronological train/validation rows: "
                f"train={len(train)}, validation={len(valid)}"
            )

        prep = ColumnTransformer(
            [
                (
                    "num",
                    Pipeline(
                        [
                            ("imp", SimpleImputer(strategy="median")),
                            ("scale", StandardScaler()),
                        ]
                    ),
                    numeric,
                ),
                (
                    "cat",
                    Pipeline(
                        [
                            ("imp", SimpleImputer(strategy="most_frequent")),
                            (
                                "onehot",
                                OneHotEncoder(
                                    handle_unknown="ignore",
                                    sparse_output=False,
                                ),
                            ),
                        ]
                    ),
                    categorical,
                ),
            ],
            remainder="drop",
        )

        candidates = {
            "Ridge": Ridge(alpha=2.0),
            "HistGradientBoosting": HistGradientBoostingRegressor(
                max_iter=100,
                learning_rate=0.06,
                max_leaf_nodes=31,
                l2_regularization=0.15,
                random_state=42,
            ),
            "RandomForest": RandomForestRegressor(
                n_estimators=45,
                max_depth=12,
                min_samples_leaf=4,
                max_features=0.65,
                n_jobs=-1,
                random_state=42,
            ),
        }

        # Model selection is intentionally bounded. This lets future dataset
        # manifests grow without making every manual retrain consume huge RAM.
        selection_train = (
            train.sample(n=30000, random_state=42)
            if len(train) > 30000
            else train
        )
        selection_valid = (
            valid.sample(n=12000, random_state=42)
            if len(valid) > 12000
            else valid
        )

        scored = []
        for name, algorithm in candidates.items():
            pipe = Pipeline(
                [
                    ("prep", clone(prep)),
                    ("model", algorithm),
                ]
            )
            pipe.fit(selection_train[features], selection_train["sales_factor"])
            pred = np.clip(
                pipe.predict(selection_valid[features]),
                0.05,
                5.0,
            )
            metrics = {
                "mae": mae(selection_valid["sales_factor"], pred),
                "rmse": rmse(selection_valid["sales_factor"], pred),
                "wape": wape(selection_valid["sales_factor"], pred),
            }
            scored.append((metrics["wape"], name, algorithm, metrics))

        scored.sort(key=lambda x: x[0])
        _, name, winning_algorithm, selection_metrics = scored[0]

        # Final validation with the winning algorithm, trained on the full
        # chronological training partition.
        best = Pipeline(
            [
                ("prep", clone(prep)),
                ("model", clone(winning_algorithm)),
            ]
        )
        best.fit(train[features], train["sales_factor"])
        final_pred = np.clip(best.predict(valid[features]), 0.05, 5.0)
        metrics = {
            "mae": mae(valid["sales_factor"], final_pred),
            "rmse": rmse(valid["sales_factor"], final_pred),
            "wape": wape(valid["sales_factor"], final_pred),
            "selection_sample_metrics": selection_metrics,
        }

        # Fit the chosen configuration on all available prepared history.
        best.fit(frame[features], frame["sales_factor"])

        metadata = {
            "model_name": MODEL_NAME,
            "model_version": MODEL_VERSION,
            "algorithm": name,
            "trained_at_utc": datetime.now(timezone.utc).isoformat(),
            "training_rows": int(len(frame)),
            "training_start": frame["date"].min().date().isoformat(),
            "training_data_until": frame["date"].max().date().isoformat(),
            "categories": sorted(
                frame["business_category"].dropna().unique().tolist()
            ),
            "feature_columns": features,
            "quality": quality_from_wape(metrics["wape"]),
            "source_business_count": int(frame["source_business_id"].nunique()),
            "candidate_algorithms": list(candidates.keys()),
            "selection_train_rows": int(len(selection_train)),
            "selection_validation_rows": int(len(selection_valid)),
        }

        bundle = {
            "model": best,
            "metadata": metadata,
            "metrics": metrics,
            "feature_columns": features,
            "numeric_features": numeric,
            "categorical_features": categorical,
        }

        save_bundle(MODEL_FILE, bundle)
        save_json(METADATA_FILE, metadata)
        save_json(METRICS_FILE, metrics)
        return {**metadata, "metrics": metrics}
