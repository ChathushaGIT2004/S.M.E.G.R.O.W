from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import json

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

from .loader import load_sentiment_training


from .config import (
    ARTIFACT_DIR as ARTIFACTS_DIR,
    MODEL_FILE,
    METADATA_FILE,
    METRICS_FILE,
    SOURCES_FILE,
    MODEL_NAME,
    MODEL_VERSION,
)


class FeedbackSentimentTrainer:
    def train_from_manifest(self):
        df, sources = load_sentiment_training()
        metadata = self.train_dataframe(df)
        ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
        SOURCES_FILE.write_text(
            json.dumps({"sources": sources}, indent=2),
            encoding="utf-8",
        )
        metadata["sources"] = sources
        return metadata

    def train_dataframe(self, df: pd.DataFrame):
        if not {"review", "sentiment"}.issubset(df.columns):
            raise ValueError(
                "Training dataframe must contain review and sentiment columns."
            )

        df = df[["review", "sentiment"]].dropna().copy()
        df["review"] = df["review"].astype(str).str.strip()
        df["sentiment"] = df["sentiment"].astype(str).str.upper().str.strip()
        df = df[df["review"].str.len() > 0]
        df = df[df["sentiment"].isin(["NEGATIVE", "NEUTRAL", "POSITIVE"])]

        X_train, X_test, y_train, y_test = train_test_split(
            df["review"],
            df["sentiment"],
            test_size=0.20,
            random_state=42,
            stratify=df["sentiment"],
        )

        pipeline = Pipeline(
            [
                (
                    "tfidf",
                    TfidfVectorizer(ngram_range=(1, 3),
                                    min_df=2
                                    ,max_df=0.98,
                                    sublinear_tf=True,
                                    max_features=150000,
                                    strip_accents="unicode",
)
                ),
                (
                    "classifier",
                    LogisticRegression(
                        max_iter=2000,
                        class_weight="balanced",
                        random_state=42,
                    ),
                ),
            ]
        )

        pipeline.fit(X_train, y_train)
        pred = pipeline.predict(X_test)

        metrics = {
            "accuracy": float(accuracy_score(y_test, pred)),
            "precision_weighted": float(
                precision_score(
                    y_test, pred, average="weighted", zero_division=0
                )
            ),
            "recall_weighted": float(
                recall_score(
                    y_test, pred, average="weighted", zero_division=0
                )
            ),
            "f1_weighted": float(
                f1_score(
                    y_test, pred, average="weighted", zero_division=0
                )
            ),
            "f1_macro": float(
                f1_score(
                    y_test, pred, average="macro", zero_division=0
                )
            ),
            "confusion_matrix": confusion_matrix(
                y_test,
                pred,
                labels=["NEGATIVE", "NEUTRAL", "POSITIVE"],
            ).tolist(),
            "classification_report": classification_report(
                y_test,
                pred,
                labels=["NEGATIVE", "NEUTRAL", "POSITIVE"],
                output_dict=True,
                zero_division=0,
            ),
        }

        ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

        metadata = {
            "model_name": MODEL_NAME,
            "model_version": MODEL_VERSION,
            "algorithm": "TFIDF_LOGISTIC_REGRESSION",
            "trained_at_utc": datetime.now(timezone.utc).isoformat(),
            "training_rows": int(len(df)),
            "train_rows": int(len(X_train)),
            "test_rows": int(len(X_test)),
            "classes": list(pipeline.classes_),
            "metrics": metrics,
        }

        # New training runs save a self-describing bundle. The runtime remains
        # backward compatible with older raw-Pipeline artifacts.
        joblib.dump(
            {
                "model": pipeline,
                "metadata": metadata,
                "metrics": metrics,
            },
            MODEL_FILE,
        )

        METADATA_FILE.write_text(
            json.dumps(metadata, indent=2),
            encoding="utf-8",
        )
        METRICS_FILE.write_text(
            json.dumps(metrics, indent=2),
            encoding="utf-8",
        )

        return metadata
