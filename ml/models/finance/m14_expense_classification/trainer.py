from __future__ import annotations

from datetime import datetime, timezone
import json

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

from .config import ALGORITHM, CATEGORIES, METADATA_FILE, METRICS_FILE, MODEL_FILE, MODEL_NAME, MODEL_VERSION, SOURCES_FILE
from .features import build_model_text
from .loader import load_expense_training


class ExpenseClassificationTrainer:
    def train_from_manifest(self) -> dict:
        df, sources = load_expense_training()
        metadata = self.train_dataframe(df)
        SOURCES_FILE.write_text(json.dumps({"sources": sources}, indent=2), encoding="utf-8")
        metadata["sources"] = sources
        METADATA_FILE.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        return metadata

    def train_dataframe(self, df: pd.DataFrame) -> dict:
        required = {"description", "category"}
        if not required.issubset(df.columns):
            raise ValueError("Expense training data must contain description and category columns.")

        work = df.copy()
        work["description"] = work["description"].fillna("").astype(str).str.strip()
        work["category"] = work["category"].fillna("").astype(str).str.upper().str.strip()
        if "amount" not in work.columns:
            work["amount"] = None
        if "business_category" not in work.columns:
            work["business_category"] = None
        work = work[(work["description"].str.len() >= 2) & work["category"].isin(CATEGORIES)].copy()

        counts = work["category"].value_counts()
        valid_categories = counts[counts >= 5].index
        work = work[work["category"].isin(valid_categories)].copy()
        if work["category"].nunique() < 2:
            raise ValueError("M14 training needs at least 2 categories with at least 5 labelled rows each.")

        work["model_text"] = [
            build_model_text(d, b, float(a) if pd.notna(a) else None)
            for d, b, a in zip(work["description"], work["business_category"], work["amount"])
        ]

        test_size = 0.20 if len(work) >= 50 else 0.25
        X_train, X_test, y_train, y_test = train_test_split(
            work["model_text"], work["category"], test_size=test_size,
            random_state=42, stratify=work["category"]
        )

        pipeline = Pipeline([
            ("tfidf", TfidfVectorizer(
                ngram_range=(1, 2), min_df=1, max_df=0.98,
                sublinear_tf=True, strip_accents="unicode", max_features=80000,
            )),
            ("classifier", LogisticRegression(
                max_iter=2500, class_weight="balanced", random_state=42,
            )),
        ])
        pipeline.fit(X_train, y_train)
        pred = pipeline.predict(X_test)

        labels = sorted(work["category"].unique().tolist())
        metrics = {
            "accuracy": float(accuracy_score(y_test, pred)),
            "precision_weighted": float(precision_score(y_test, pred, average="weighted", zero_division=0)),
            "recall_weighted": float(recall_score(y_test, pred, average="weighted", zero_division=0)),
            "f1_weighted": float(f1_score(y_test, pred, average="weighted", zero_division=0)),
            "f1_macro": float(f1_score(y_test, pred, average="macro", zero_division=0)),
            "confusion_matrix_labels": labels,
            "confusion_matrix": confusion_matrix(y_test, pred, labels=labels).tolist(),
            "classification_report": classification_report(y_test, pred, labels=labels, output_dict=True, zero_division=0),
        }

        bundle = {
            "model": pipeline,
            "metadata": {
                "model_id": "M14",
                "model_name": MODEL_NAME,
                "model_version": MODEL_VERSION,
                "algorithm": ALGORITHM,
                "trained_at_utc": datetime.now(timezone.utc).isoformat(),
                "training_rows": int(len(work)),
                "train_rows": int(len(X_train)),
                "test_rows": int(len(X_test)),
                "classes": list(pipeline.classes_),
            },
            "metrics": metrics,
        }
        MODEL_FILE.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(bundle, MODEL_FILE)
        METRICS_FILE.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
        METADATA_FILE.write_text(json.dumps(bundle["metadata"], indent=2), encoding="utf-8")
        return {**bundle["metadata"], "metrics": metrics}
