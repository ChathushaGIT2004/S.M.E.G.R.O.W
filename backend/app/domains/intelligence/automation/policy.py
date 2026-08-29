from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from app.integrations.ai_policy import resolve_ai_features
from app.internal_api.ml_data.service import MLDataService


MODEL_FEATURE_REQUIREMENTS = {
    "SALES_FORECAST": "SALES_FORECAST",
    "DEMAND_FORECAST": "DEMAND_FORECAST",
    "STOCK_RECOMMENDATION": "STOCK_RECOMMENDATION",
    "BUSINESS_SCORE": "BUSINESS_SCORE",
    "FEEDBACK_SENTIMENT": "FEEDBACK_SENTIMENT",
    "EXTERNAL_RISK": "EXTERNAL_RISK",
    "FINANCIAL_ANOMALY": "FINANCIAL_ANOMALY",
    "SUPPLIER_LEAD_TIME": "STOCK_RECOMMENDATION",
    "INVENTORY_MOVEMENT": "DEMAND_FORECAST",
    "DYNAMIC_REORDER": "STOCK_RECOMMENDATION",
    "EVENT_AWARE_PLANNING": "SALES_FORECAST",
}

DAILY_OPERATIONAL = [
    "SALES_FORECAST",
    "DEMAND_FORECAST",
    "BUSINESS_SCORE",
    "FEEDBACK_SENTIMENT",
    "FINANCIAL_ANOMALY",
    "SUPPLIER_LEAD_TIME",
    "INVENTORY_MOVEMENT",
    "DYNAMIC_REORDER",
    "EVENT_AWARE_PLANNING",
]

WEEKLY_STRATEGIC = [
    "STOCK_RECOMMENDATION",
    "EXTERNAL_RISK",
]

DOMAIN_MODELS = {
    "business": ["SALES_FORECAST", "BUSINESS_SCORE", "FINANCIAL_ANOMALY", "EVENT_AWARE_PLANNING"],
    "sales": ["SALES_FORECAST", "EVENT_AWARE_PLANNING"],
    "inventory": [
        "EVENT_AWARE_PLANNING",
        "DEMAND_FORECAST",
        "SUPPLIER_LEAD_TIME",
        "INVENTORY_MOVEMENT",
        "DYNAMIC_REORDER",
    ],
    "suppliers": ["SUPPLIER_LEAD_TIME"],
    "expenses": ["FINANCIAL_ANOMALY"],
    "finance": ["BUSINESS_SCORE", "FINANCIAL_ANOMALY"],
    "accounting": ["FINANCIAL_ANOMALY"],
    "customers": ["FEEDBACK_SENTIMENT"],
    "all": DAILY_OPERATIONAL + WEEKLY_STRATEGIC,
}


@dataclass
class AIAccessPolicy:
    plan_name: str
    planfeatures: dict[str, Any]
    enabled_features: set[str]
    scheduled_ai: bool
    schedule_cadence: str
    on_demand_ai: bool
    on_demand_limit_per_day: int
    on_demand_cooldown_seconds: int

    def allows_prediction(self, prediction_type: str) -> bool:
        required = MODEL_FEATURE_REQUIREMENTS.get(prediction_type.upper())
        return required is None or required in self.enabled_features

    def models_for_domain(self, domain: str) -> list[str]:
        return [
            x
            for x in DOMAIN_MODELS.get(domain.lower(), [])
            if self.allows_prediction(x)
        ]

    def models_for_frequency(self, frequency: str) -> list[str]:
        frequency = frequency.upper()
        if not self.scheduled_ai:
            return []

        daily_override = self.planfeatures.get("ai_daily_models")
        weekly_override = self.planfeatures.get("ai_weekly_models")

        if frequency == "DAILY":
            if self.schedule_cadence not in {"DAILY", "BOTH"}:
                return []
            raw = daily_override if isinstance(daily_override, list) else DAILY_OPERATIONAL
        elif frequency == "WEEKLY":
            if self.schedule_cadence not in {"WEEKLY", "DAILY", "BOTH"}:
                return []
            if isinstance(weekly_override, list):
                raw = weekly_override
            elif self.schedule_cadence == "WEEKLY":
                # BASIC-style plans receive their enabled operational and
                # strategic insights in one weekly batch.
                raw = DAILY_OPERATIONAL + WEEKLY_STRATEGIC
            else:
                # DAILY/BOTH plans already receive operational models daily;
                # weekly is reserved for slower strategic analyses.
                raw = WEEKLY_STRATEGIC
        else:
            return []

        return [str(x).upper() for x in raw if self.allows_prediction(str(x).upper())]


class SubscriptionAIPolicy:
    def __init__(self) -> None:
        self.ml_data = MLDataService()

    def resolve(self, db: Session, business_id: int) -> AIAccessPolicy:
        subscription = self.ml_data.get_subscription(db, business_id)
        plan_name = str(subscription.get("plan_name") or "FREE").strip().upper()
        features = subscription.get("planfeatures") or {}
        if not isinstance(features, dict):
            features = {}

        enabled_features = resolve_ai_features(plan_name, features)

        explicit_scheduled = features.get("scheduled_ai")
        explicit_cadence = str(features.get("ai_schedule") or "").upper()
        explicit_on_demand = features.get("on_demand_ai")

        if explicit_scheduled is not None:
            scheduled_ai = bool(explicit_scheduled)
        else:
            scheduled_ai = plan_name not in {"FREE", "TRIAL_FREE"}

        if explicit_cadence in {"DAILY", "WEEKLY", "BOTH", "DISABLED"}:
            cadence = explicit_cadence
        elif "PREMIUM" in plan_name or "PRO" in plan_name or "STANDARD" in plan_name:
            cadence = "DAILY"
        elif "BASIC" in plan_name:
            cadence = "WEEKLY"
        else:
            cadence = "DISABLED"

        if explicit_on_demand is not None:
            on_demand_ai = bool(explicit_on_demand)
        else:
            on_demand_ai = "PREMIUM" in plan_name or "PRO" in plan_name

        limit = int(features.get("on_demand_limit_per_day") or 10)
        cooldown = int(features.get("on_demand_cooldown_seconds") or 300)

        return AIAccessPolicy(
            plan_name=plan_name,
            planfeatures=features,
            enabled_features=enabled_features,
            scheduled_ai=scheduled_ai and cadence != "DISABLED",
            schedule_cadence=cadence,
            on_demand_ai=on_demand_ai,
            on_demand_limit_per_day=max(1, limit),
            on_demand_cooldown_seconds=max(0, cooldown),
        )


policy = SubscriptionAIPolicy()
