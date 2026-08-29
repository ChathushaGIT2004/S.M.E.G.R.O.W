from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ml.core.admin_training import model_status


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def read(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def write(path: Path, value: dict[str, Any]) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, indent=2, default=str), encoding="utf-8")
    tmp.replace(path)


def train(model_id: str) -> dict[str, Any]:
    if model_id == "M01":
        from ml.models.forecasting.m01_temporal_context.trainer import TemporalEventTrainer
        return TemporalEventTrainer().train()
    if model_id == "M02":
        from ml.models.forecasting.m01_temporal_context.service import TemporalEventService
        from ml.models.forecasting.m02_global_sales_baseline.config import TRAINING_SOURCES_FILE
        from ml.models.forecasting.m02_global_sales_baseline.loader import load_global_sales_from_manifest
        from ml.models.forecasting.m02_global_sales_baseline.trainer import GlobalSalesTrainer
        from ml.core.artifacts import save_json
        frame, sources = load_global_sales_from_manifest()
        result = GlobalSalesTrainer(TemporalEventService()).train_dataframe(frame)
        save_json(TRAINING_SOURCES_FILE, {"sources": sources})
        return {**result, "sources": sources}
    if model_id == "M08":
        from ml.models.forecasting.m01_temporal_context.service import TemporalEventService
        from ml.models.forecasting.m08_demand_forecast.trainer import GlobalDemandTrainer
        return GlobalDemandTrainer(TemporalEventService()).train_from_model2_manifest()
    if model_id == "M10":
        from ml.models.customer_intelligence.m10_feedback_sentiment.trainer import FeedbackSentimentTrainer
        return FeedbackSentimentTrainer().train_from_manifest()
    if model_id == "M11":
        csv_path = os.getenv("SMEGROW_M11_TRAINING_CSV")
        if not csv_path:
            raise ValueError("SMEGROW_M11_TRAINING_CSV is not configured.")
        from ml.models.customer_intelligence.m11_customer_review_intelligence.trainers import train_all
        return train_all(csv_path)
    if model_id == "M14":
        from ml.models.finance.m14_expense_classification.trainer import ExpenseClassificationTrainer
        return ExpenseClassificationTrainer().train_from_manifest()
    raise ValueError(f"{model_id} does not have an independent manual trainer.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-id", required=True)
    parser.add_argument("--run-file", required=True)
    args = parser.parse_args()
    model_id = args.model_id.upper()
    path = Path(args.run_file)
    run = read(path)
    run["status"] = "RUNNING"
    run["started_at"] = now()
    write(path, run)
    try:
        result = train(model_id)
        refreshed = model_status(model_id)
        run["status"] = "COMPLETED"
        run["completed_at"] = now()
        run["result"] = {
            "trainer_result": result,
            "model_version": refreshed.get("model_version"),
            "trained_at": refreshed.get("trained_at"),
            "metrics": refreshed.get("metrics") or {},
        }
        run["error"] = None
    except Exception as exc:
        run["status"] = "FAILED"
        run["completed_at"] = now()
        run["error"] = str(exc)
    write(path, run)


if __name__ == "__main__":
    main()
