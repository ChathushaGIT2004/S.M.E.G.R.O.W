from __future__ import annotations

from typing import Any

import httpx
from fastapi import HTTPException

from app.core.config import settings


class MLClient:
    def __init__(self, base_url=None, timeout=120.0):
        self.base_url = (
            base_url or settings.SMEGROW_ML_URL
        ).rstrip("/")
        self.timeout = float(timeout)

    @staticmethod
    def _response_detail(response: httpx.Response) -> Any:
        try:
            return response.json()
        except Exception:
            return response.text

    def _post(self, path, payload):
        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(self.base_url + path, json=payload)

            if response.is_error:
                raise HTTPException(
                    status_code=response.status_code,
                    detail={
                        "message": "ML service returned an error.",
                        "ml_status": response.status_code,
                        "ml_endpoint": path,
                        "ml_error": self._response_detail(response),
                    },
                )

            return response.json()

        except HTTPException:
            raise
        except httpx.ConnectError as exc:
            raise HTTPException(
                status_code=503,
                detail=f"ML service is offline at {self.base_url}: {exc}",
            ) from exc
        except httpx.TimeoutException as exc:
            raise HTTPException(
                status_code=504,
                detail=f"ML service timed out after {self.timeout:g}s: {exc}",
            ) from exc
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=503,
                detail=f"ML communication error: {exc}",
            ) from exc
        except ValueError as exc:
            raise HTTPException(
                status_code=502,
                detail=f"ML service returned invalid JSON: {exc}",
            ) from exc

    def _get(self, path, headers=None):
        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.get(self.base_url + path, headers=headers or {})

            if response.is_error:
                raise HTTPException(
                    status_code=response.status_code,
                    detail={
                        "message": "ML service returned an error.",
                        "ml_status": response.status_code,
                        "ml_endpoint": path,
                        "ml_error": self._response_detail(response),
                    },
                )
            return response.json()
        except HTTPException:
            raise
        except httpx.ConnectError as exc:
            raise HTTPException(status_code=503, detail=f"ML service is offline at {self.base_url}: {exc}") from exc
        except httpx.TimeoutException as exc:
            raise HTTPException(status_code=504, detail=f"ML service timed out after {self.timeout:g}s: {exc}") from exc
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=503, detail=f"ML communication error: {exc}") from exc

    def _admin_headers(self):
        key = settings.SMEGROW_ML_ADMIN_KEY.strip()
        if not key:
            raise HTTPException(status_code=503, detail="SMEGROW_ML_ADMIN_KEY is not configured on the backend.")
        return {"X-SMEGROW-ML-ADMIN-KEY": key}

    def admin_models(self):
        return self._get("/admin/models", headers=self._admin_headers())

    def admin_model(self, model_id):
        return self._get(f"/admin/models/{model_id}", headers=self._admin_headers())

    def health(self):
        try:
            with httpx.Client(timeout=min(self.timeout, 10.0)) as client:
                response = client.get(self.base_url + "/health")
                response.raise_for_status()
                return response.json()
        except httpx.HTTPError as exc:
            return {
                "success": False,
                "service": "SMEGROW ML",
                "status": "OFFLINE",
                "error": str(exc),
            }

    def sales_forecast(self, **kwargs):
        return self._post("/forecast/sales", kwargs)

    def demand_forecast(self, **kwargs):
        return self._post("/forecast/demand", kwargs)

    def stock_recommendation(self, **kwargs):
        return self._post("/recommendations/stock", kwargs)

    def business_performance(self, **kwargs):
        return self._post("/analysis/business-performance", kwargs)

    def feedback_sentiment(self, **kwargs):
        return self._post("/analysis/feedback-sentiment", kwargs)

    def external_risk(self, **kwargs):
        return self._post("/analysis/external-risk", kwargs)

    def expense_classification(self, **kwargs):
        return self._post("/analysis/expense-classification", kwargs)

    def financial_anomaly(self, **kwargs):
        return self._post("/analysis/financial-anomaly", kwargs)

    def supplier_lead_time(self, **kwargs):
        return self._post("/analysis/supplier-lead-time", kwargs)

    def inventory_movement(self, **kwargs):
        return self._post("/analysis/inventory-movement", kwargs)

    def dynamic_reorder(self, **kwargs):
        return self._post("/recommendations/dynamic-reorder", kwargs)

    def event_aware_planning(self, **kwargs):
        return self._post("/analysis/event-aware-planning", kwargs)
