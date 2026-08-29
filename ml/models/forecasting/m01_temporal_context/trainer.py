import json
from datetime import datetime, timezone
import joblib

from .config import *
from .loader import load_events_from_manifest, split_event_dataframe
from .engine import SriLankaTemporalEventEngine
from .evaluator import evaluate_event_source, evaluate_context


class TemporalEventTrainer:
    def __init__(self, manifest_path=DATASET_MANIFEST):
        self.manifest_path = manifest_path

    def train(self):
        ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
        all_events, source_report = load_events_from_manifest(self.manifest_path)
        seasonal, crisis = split_event_dataframe(all_events)
        engine = SriLankaTemporalEventEngine(seasonal)

        start = seasonal["start_date"].min().normalize()
        end = seasonal["end_date"].max().normalize()
        context = engine.generate(start, end)

        source_validation = evaluate_event_source(all_events, seasonal, crisis)
        context_validation = evaluate_context(context)
        if not context_validation["valid"]:
            raise ValueError(f"Context validation failed: {context_validation['problems']}")

        trained_at = datetime.now(timezone.utc).isoformat()
        features = [c for c in context.columns if c != "date"]

        bundle = {
            "model_name": MODEL_NAME,
            "model_version": MODEL_VERSION,
            "model_type": MODEL_TYPE,
            "trained_at_utc": trained_at,
            "coverage_start": start.date().isoformat(),
            "coverage_end": end.date().isoformat(),
            "seasonal_events": seasonal,
            "crisis_events": crisis,
            "event_types": engine.event_types,
            "feature_columns": features,
            "source_validation": source_validation,
            "context_validation": context_validation,
            "training_sources": source_report,
        }
        joblib.dump(bundle, MODEL_FILE)

        metadata = {
            "model_name": MODEL_NAME,
            "model_version": MODEL_VERSION,
            "model_type": MODEL_TYPE,
            "trained_at_utc": trained_at,
            "coverage_start": start.date().isoformat(),
            "coverage_end": end.date().isoformat(),
            "event_type_count": len(engine.event_types),
            "seasonal_event_count": len(seasonal),
            "crisis_event_count": len(crisis),
            "dataset_count": len(source_report),
        }
        METADATA_FILE.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        VALIDATION_FILE.write_text(json.dumps({
            "source_validation": source_validation,
            "context_validation": context_validation
        }, indent=2), encoding="utf-8")
        FEATURE_SCHEMA_FILE.write_text(json.dumps({
            "date_column": "date",
            "feature_columns": features,
            "event_types": engine.event_types
        }, indent=2), encoding="utf-8")
        TRAINING_SOURCES_FILE.write_text(json.dumps({"sources": source_report}, indent=2), encoding="utf-8")
        return metadata
