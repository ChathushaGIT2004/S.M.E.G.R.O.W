import pandas as pd

from ml.core.contracts import ModelSignal
from ml.core.readiness import assess_business_readiness
from ml.models.forecasting.m07_sales_ensemble.service import EnsembleService


def _signal(model_key: str, value: float, confidence: float, quality: float):
    return ModelSignal(
        model_key=model_key,
        available=True,
        daily_forecast=[
            {"date": "2026-08-22", "predicted_revenue": value},
            {"date": "2026-08-23", "predicted_revenue": value},
        ],
        total_forecast=value * 2,
        confidence=confidence,
        quality=quality,
    ).to_dict()


def test_readiness_empty():
    readiness = assess_business_readiness(pd.DataFrame())
    assert readiness["readiness_score"] == 0.0
    assert readiness["short_term_ready"] is False
    assert readiness["long_term_ready"] is False


def test_ensemble_weights_sum_one():
    signals = [
        _signal("MODEL_2", 100.0, 0.70, 0.70),
        _signal("MODEL_6", 120.0, 0.90, 0.90),
    ]
    out = EnsembleService().combine(
        signals,
        readiness={"readiness_score": 0.80},
    )
    assert out["available"] is True
    assert abs(sum(out["weights"].values()) - 1.0) < 0.001
    assert 200.0 <= out["total_forecast"] <= 240.0


def test_unavailable_signals_are_ignored():
    signals = [
        _signal("MODEL_2", 100.0, 0.75, 0.80),
        ModelSignal(
            model_key="MODEL_5",
            available=False,
            reason="Not enough local history.",
        ).to_dict(),
    ]
    out = EnsembleService().combine(
        signals,
        readiness={"readiness_score": 0.30},
    )
    assert out["available"] is True
    assert out["models_used"] == ["MODEL_2"]
    assert out["weights"]["MODEL_2"] == 1.0
