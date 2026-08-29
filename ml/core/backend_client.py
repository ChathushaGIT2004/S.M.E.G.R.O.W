from __future__ import annotations

import os

import httpx
import pandas as pd


class SMEGROWBackendClient:
    def __init__(
        self,
        base_url=None,
        service_key=None,
        timeout=60.0,
    ):
        self.base_url = (
            base_url
            or os.getenv(
                "SMEGROW_BACKEND_URL",
                "http://127.0.0.1:8000",
            )
        ).rstrip("/")

        self.service_key = (
            service_key
            or os.getenv(
                "SMEGROW_ML_SERVICE_KEY",
                "dev-ml-key",
            )
        )

        self.timeout = timeout

    def _get(self, path, params=None):
        # Remove None values so FastAPI does not receive:
        # ?days=
        # which causes 422 for Optional[int] query parameters.
        clean_params = {
            key: value
            for key, value in (params or {}).items()
            if value is not None
        }

        with httpx.Client(timeout=self.timeout) as client:
            response = client.get(
                self.base_url + path,
                params=clean_params,
                headers={
                    "X-ML-Service-Key": self.service_key,
                },
            )

            response.raise_for_status()

            payload = response.json()

            # Supports both:
            # {"data": [...]}
            # and direct JSON responses.
            return payload.get("data", payload)

    def get_business_profile(
        self,
        db,
        business_id,
    ):
        return self._get(
            f"/internal/ml-data/business/{business_id}"
        )

    def get_business_sales_lines(
        self,
        db,
        business_id,
        days=None,
    ):
        return pd.DataFrame(
            self._get(
                f"/internal/ml-data/sales/{business_id}",
                {
                    "days": days,
                },
            )
        )

    def get_all_recent_sales_lines(
        self,
        db,
        days=240,
    ):
        return pd.DataFrame(
            self._get(
                "/internal/ml-data/sales",
                {
                    "days": days,
                },
            )
        )

    def get_business_daily_sales(
        self,
        db,
        business_id,
        days=None,
    ):
        from ml.core.features import aggregate_daily_sales

        return aggregate_daily_sales(
            self.get_business_sales_lines(
                db,
                business_id,
                days,
            )
        )

    def get_all_recent_daily_sales(
        self,
        db,
        days=240,
    ):
        from ml.core.features import aggregate_daily_sales

        return aggregate_daily_sales(
            self.get_all_recent_sales_lines(
                db,
                days,
            )
        )

    def get_subscription(
        self,
        db,
        business_id,
    ):
        return self._get(
            f"/internal/ml-data/subscription/{business_id}"
        )

    def get_inventory_items(
        self,
        db,
        business_id,
    ):
        return pd.DataFrame(
            self._get(
                f"/internal/ml-data/inventory/{business_id}"
            )
        )

    def get_product_daily_demand(
        self,
        db,
        business_id,
        inventory_id,
        days=None,
    ):
        return pd.DataFrame(
            self._get(
                f"/internal/ml-data/demand/"
                f"{business_id}/{inventory_id}",
                {
                    "days": days,
                },
            )
        )

    def get_feedbacks(
        self,
        db,
        business_id,
        days=None,
    ):
        return pd.DataFrame(
            self._get(
                f"/internal/ml-data/feedback/{business_id}",
                {
                    "days": days,
                },
            )
        )


    def get_purchase_orders(
        self,
        db,
        business_id,
        days=1095,
    ):
        return pd.DataFrame(
            self._get(
                f"/internal/ml-data/purchase-orders/{business_id}",
                {"days": days},
            )
        )

    def get_stock_movements(
        self,
        db,
        business_id,
        days=365,
    ):
        return pd.DataFrame(
            self._get(
                f"/internal/ml-data/stock-movements/{business_id}",
                {"days": days},
            )
        )

    def get_financial_events(
        self,
        db,
        business_id,
        days=365,
    ):
        return pd.DataFrame(
            self._get(
                f"/internal/ml-data/financial-events/{business_id}",
                {"days": days},
            )
        )

    def get_business_financial_snapshot(
        self,
        db,
        business_id,
        lookback_days=90,
    ):
        return self._get(
            f"/internal/ml-data/finance/{business_id}",
            {
                "lookback_days": lookback_days,
            },
        )


SMEGROWDataAdapter = SMEGROWBackendClient