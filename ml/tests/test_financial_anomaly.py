from datetime import date, timedelta

import pandas as pd

from ml.models.risk.m15_financial_anomaly.service import FinancialAnomalyService


def _events(count=80, include_outlier=True):
    start = date(2026, 1, 1)
    rows = []
    for i in range(count):
        rows.append({
            "event_id": f"TX_{i+1}",
            "event_date": start + timedelta(days=i),
            "amount": 1000 + (i % 8) * 60,
            "event_kind": "FINANCIAL_TRANSACTION",
            "direction": "DEBIT",
            "method": "CASH" if i % 3 else "BANK_TRANSFER",
            "category": "INVENTORY_PURCHASE" if i % 5 else "UTILITIES",
            "reference_type": "EXPENSE",
            "description": "normal business payment",
        })
    if include_outlier:
        rows.append({
            "event_id": "TX_999",
            "event_date": start + timedelta(days=count),
            "amount": 275000,
            "event_kind": "FINANCIAL_TRANSACTION",
            "direction": "DEBIT",
            "method": "CHEQUE",
            "category": "OTHER",
            "reference_type": "MANUAL",
            "description": "unusual one-off payment",
        })
    return pd.DataFrame(rows)


class Adapter:
    def __init__(self, frame):
        self.frame = frame

    def get_financial_events(self, db, business_id, days=365):
        return self.frame.copy()


def test_m15_detects_large_unusual_transaction():
    result = FinancialAnomalyService(adapter=Adapter(_events())).analyze(
        None, business_id=7, lookback_days=365, max_results=10
    )
    assert result["available"] is True
    assert result["algorithm"] == "ISOLATION_FOREST_PLUS_ROBUST_FINANCIAL_FEATURES"
    assert any(item["event_id"] == "TX_999" for item in result["anomalies"])


def test_m15_requires_minimum_history():
    result = FinancialAnomalyService(adapter=Adapter(_events(count=10, include_outlier=False))).analyze(
        None, business_id=7
    )
    assert result["available"] is False
    assert result["event_count"] == 10
    assert result["minimum_events"] == 30
