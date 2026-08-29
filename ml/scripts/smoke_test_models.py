import sys
from pathlib import Path

import pandas as pd

BACKEND = Path(__file__).resolve().parent.parent
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from ml.models.forecasting.m02_global_sales_baseline.service import GlobalSalesService
from ml.models.forecasting.m01_temporal_context.service import TemporalEventService


def main():
    temporal = TemporalEventService()
    context = temporal.get_context("2026-08-21", "2026-08-23")
    assert len(context) == 3

    selected_daily = pd.DataFrame(
        {
            "business_id": [1] * 40,
            "date": pd.date_range("2026-07-01", periods=40, freq="D"),
            "daily_revenue": [10000 + (i % 7) * 500 for i in range(40)],
            "daily_quantity": [1] * 40,
            "invoice_count": [1] * 40,
            "line_count": [1] * 40,
            "unique_items": [1] * 40,
            "unique_customers": [1] * 40,
            "daily_gross_profit": [2000] * 40,
        }
    )

    signal = GlobalSalesService().predict(
        selected_daily=selected_daily,
        category="FOOD_GROCERIES",
        start_date=pd.Timestamp("2026-08-22"),
        horizon_days=7,
        temporal_service=temporal,
    )

    assert signal["available"] is True
    assert len(signal["daily_forecast"]) == 7

    print("AI MODEL SMOKE TEST PASSED")
    print("Model 1 context rows:", len(context))
    print("Model 2 algorithm:", signal.get("algorithm"))
    print("Model 2 total sample forecast:", signal.get("total_forecast"))


if __name__ == "__main__":
    main()
