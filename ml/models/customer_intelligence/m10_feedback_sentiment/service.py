from __future__ import annotations

from collections import Counter
from pathlib import Path
import re
from typing import Any

from ml.core.artifacts import load_bundle, load_json
from .config import MODEL_FILE, METADATA_FILE, METRICS_FILE, MODEL_NAME, MODEL_VERSION

POS = {
    "good", "great", "excellent", "love", "happy", "fast", "best",
    "nice", "quality", "recommend", "friendly", "helpful", "fresh", "worth",
}
NEG = {
    "bad", "poor", "terrible", "hate", "slow", "worst", "broken", "late",
    "expensive", "disappointed", "rude", "dirty", "damaged", "delay",
}
STOP = {
    "the", "a", "an", "and", "or", "is", "it", "this", "that", "was",
    "were", "to", "of", "for", "in", "on", "with", "very", "i", "we", "you",
}


class FeedbackSentimentService:
    """M10 customer-feedback sentiment service.

    The loader is backward compatible with both artifact formats used by
    SMEGROW:
      1. legacy/raw sklearn Pipeline saved directly with joblib;
      2. bundle dict containing model/metadata/metrics.

    This prevents the previous ``KeyError: 'model'`` when an older trained
    Pipeline is present in ``storage/models/M10/active``.
    """

    def __init__(self, adapter=None):
        if adapter is None:
            from ml.core.backend_client import SMEGROWDataAdapter
            adapter = SMEGROWDataAdapter()
        self.adapter = adapter

    @staticmethod
    def _fallback(text: str, rating: int):
        words = set(re.findall(r"[a-zA-Z']+", str(text).lower()))
        score = len(words & POS) - len(words & NEG)
        if rating >= 4:
            score += 2
        elif rating <= 2:
            score -= 2
        sentiment = "POSITIVE" if score > 0 else "NEGATIVE" if score < 0 else "NEUTRAL"
        conf = min(0.75, 0.5 + abs(score) * 0.05)
        return sentiment, conf, {"method": "RATING_PLUS_LEXICON_FALLBACK"}

    @staticmethod
    def _artifact() -> tuple[Any | None, dict[str, Any], dict[str, Any]]:
        if not Path(MODEL_FILE).exists():
            return None, {}, {}

        raw = load_bundle(MODEL_FILE)
        metadata = load_json(METADATA_FILE, default={}) or {}
        metrics = load_json(METRICS_FILE, default={}) or {}

        if isinstance(raw, dict) and "model" in raw:
            model = raw.get("model")
            metadata = raw.get("metadata") or metadata
            metrics = raw.get("metrics") or metadata.get("metrics") or metrics
        else:
            # Legacy/current training files save the sklearn Pipeline directly.
            model = raw
            # The metadata produced by the trainer contains the authoritative
            # metrics. Prefer it over any stale legacy metrics.json file.
            metrics = metadata.get("metrics") or metrics

        return model, metadata, metrics

    def analyze_business(self, db, *, business_id: int, days: int = 365):
        df = self.adapter.get_feedbacks(db, business_id, days=days)
        if df is None or df.empty:
            return {
                "available": False,
                "reason": "No feedback records are available.",
                "feedback_count": 0,
            }

        model, metadata, metrics = self._artifact()
        results = []

        for _, row in df.iterrows():
            text = str(row.get("comment") or "").strip()
            try:
                rating = int(row.get("rating") or 0)
            except (TypeError, ValueError):
                rating = 0

            if model is not None and text:
                try:
                    label = str(model.predict([text])[0]).upper()
                    try:
                        proba = model.predict_proba([text])[0]
                        classes = list(model.classes_)
                        conf = float(max(proba))
                        probs = {
                            str(c): round(float(p), 4)
                            for c, p in zip(classes, proba)
                        }
                    except Exception:
                        conf = float(metadata.get("quality") or 0.65)
                        probs = {}
                    meta = {
                        "method": metadata.get("algorithm") or "TRAINED_SENTIMENT_MODEL",
                        "probabilities": probs,
                    }
                except Exception:
                    # A damaged/incompatible artifact should not break CRM.
                    label, conf, meta = self._fallback(text, rating)
                    meta["artifact_fallback"] = True
            else:
                label, conf, meta = self._fallback(text, rating)

            results.append({
                "feedback_id": int(row["feedback_id"]),
                "rating": rating,
                "sentiment": label,
                "confidence": round(float(conf), 4),
                "comment": text,
                "meta": meta,
            })

        counts = Counter(x["sentiment"] for x in results)
        n = len(results)
        score = ((counts["POSITIVE"] + 0.5 * counts["NEUTRAL"]) / n * 100) if n else 0
        avg_rating = float(df["rating"].mean())

        negatives = [
            x["comment"] for x in results
            if x["sentiment"] == "NEGATIVE" and x["comment"]
        ]
        tokens = []
        for text in negatives:
            tokens.extend(
                w for w in re.findall(r"[a-zA-Z]{3,}", text.lower())
                if w not in STOP
            )
        themes = [
            {"term": word, "count": count}
            for word, count in Counter(tokens).most_common(8)
        ]

        confidence = sum(x["confidence"] for x in results) / n if n else 0
        actions = []
        if counts["NEGATIVE"] > 0:
            actions.append(
                f"Review the {counts['NEGATIVE']} negative feedback item(s), "
                "especially recurring themes."
            )
        if avg_rating < 3.5:
            actions.append(
                "Average customer rating is below 3.5/5; prioritize "
                "service/product quality improvements."
            )
        if not actions:
            actions.append(
                "Customer feedback is generally healthy; continue monitoring "
                "sentiment and recurring topics."
            )

        return {
            "available": True,
            "business_id": business_id,
            "days": int(days),
            "feedback_count": n,
            "sentiment_score": round(score, 2),
            "average_rating": round(avg_rating, 2),
            "counts": dict(counts),
            "negative_themes": themes,
            "confidence": round(confidence, 4),
            "risk_level": "HIGH" if score < 40 else "MEDIUM" if score < 65 else "LOW",
            "model_name": metadata.get("model_name") or (MODEL_NAME if model is not None else "SMEGROW Feedback Sentiment Fallback"),
            "model_version": metadata.get("model_version") or (MODEL_VERSION if model is not None else "fallback-1.0"),
            "algorithm": metadata.get("algorithm") or ("TRAINED_SENTIMENT_MODEL" if model is not None else "RATING_PLUS_LEXICON"),
            "metrics": metrics,
            "actions": actions,
            "items": results,
        }
