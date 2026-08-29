from __future__ import annotations

import re


def normalize_text(value: object) -> str:
    text = str(value or "").lower().strip()
    text = re.sub(r"[^a-z0-9%&+./ -]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def amount_bucket(amount: float | None) -> str:
    if amount is None:
        return "amount_unknown"
    value = max(0.0, float(amount))
    if value < 1000:
        return "amount_micro"
    if value < 5000:
        return "amount_small"
    if value < 25000:
        return "amount_medium"
    if value < 100000:
        return "amount_large"
    return "amount_very_large"


def build_model_text(description: object, business_category: object = None, amount: float | None = None) -> str:
    description_text = normalize_text(description)
    business = normalize_text(business_category) or "unknown_business"
    return f"{description_text} __business_{business.replace(' ', '_')} __{amount_bucket(amount)}"
