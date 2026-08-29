from __future__ import annotations

from collections import defaultdict
from pathlib import Path
import re
import joblib

from .config import ALGORITHM, CATEGORIES, CONFIRMATION_THRESHOLD, MODEL_FILE, MODEL_NAME, MODEL_VERSION
from .features import build_model_text, normalize_text

# Weighted domain vocabulary used only when no trained M14 artifact is available.
# It keeps the feature usable for development while clearly identifying itself as a fallback.
KEYWORDS = {
    "INVENTORY_PURCHASE": {
        "stock": 2.5, "inventory": 2.5, "raw material": 3.0, "raw materials": 3.0,
        "goods purchased": 3.0, "purchase goods": 2.5, "supplier stock": 2.5, "packaging": 1.5,
        "ingredients": 2.0, "merchandise": 2.5,
    },
    "TRANSPORTATION": {
        "transport": 3.0, "delivery": 2.0, "courier": 2.5, "fuel": 2.5, "petrol": 2.5,
        "diesel": 2.5, "bus fare": 2.5, "taxi": 2.0, "tuk": 2.0, "lorry hire": 3.0,
    },
    "UTILITIES": {
        "electricity": 3.0, "water bill": 3.0, "utility": 2.5, "utilities": 2.5,
        "ceb": 3.0, "water board": 3.0, "gas bill": 2.5,
    },
    "RENT": {"rent": 3.5, "shop rent": 4.0, "office rent": 4.0, "lease rental": 3.0},
    "SALARY_PAYROLL": {
        "salary": 3.5, "salaries": 3.5, "wage": 3.5, "wages": 3.5, "payroll": 4.0,
        "overtime": 2.5, "employee pay": 3.5, "staff payment": 3.5,
    },
    "MAINTENANCE_REPAIR": {
        "repair": 3.5, "maintenance": 3.5, "service machine": 3.0, "machine service": 3.0,
        "vehicle service": 2.5, "replacement part": 2.0, "spare part": 2.0,
    },
    "MARKETING_ADVERTISING": {
        "advertising": 3.5, "advertisement": 3.5, "marketing": 3.5, "facebook ad": 4.0,
        "instagram ad": 4.0, "promotion": 2.5, "printing flyers": 3.0, "banner": 2.5,
    },
    "OFFICE_ADMIN": {
        "stationery": 3.0, "printing": 2.0, "photocopy": 2.5, "office supplies": 3.5,
        "paper": 1.5, "toner": 2.5, "admin": 2.0,
    },
    "PROFESSIONAL_SERVICES": {
        "accountant": 3.5, "accounting fee": 4.0, "lawyer": 3.5, "legal fee": 4.0,
        "consultant": 3.5, "consulting": 3.0, "audit fee": 4.0, "professional fee": 3.5,
    },
    "BANK_FINANCE_CHARGES": {
        "bank charge": 4.0, "bank fee": 4.0, "interest": 2.5, "loan interest": 4.0,
        "card fee": 3.0, "transaction fee": 3.0, "finance charge": 4.0,
    },
    "TAX_GOVERNMENT_FEES": {
        "tax": 3.0, "vat": 3.5, "income tax": 4.0, "government fee": 3.5,
        "license fee": 3.0, "licence fee": 3.0, "registration fee": 2.5, "ird": 3.5,
    },
    "INSURANCE": {"insurance": 4.0, "premium": 2.5, "policy payment": 3.5},
    "EQUIPMENT_ASSET": {
        "machine": 2.5, "equipment": 3.0, "laptop": 3.0, "computer": 3.0, "printer": 2.5,
        "furniture": 2.5, "freezer": 3.0, "scale": 2.0, "sealer": 2.5,
    },
    "COMMUNICATION_INTERNET": {
        "internet": 3.5, "wifi": 3.5, "broadband": 3.5, "phone bill": 3.5,
        "mobile bill": 3.5, "data package": 3.0, "telephone": 3.0,
    },
}


class ExpenseClassificationService:
    def __init__(self, model_file: Path = MODEL_FILE):
        self.model_file = Path(model_file)
        self._bundle = None

    def _load(self):
        if self._bundle is None and self.model_file.exists():
            loaded = joblib.load(self.model_file)
            # Accept the final M14 bundle contract and raw sklearn pipelines for resilience.
            self._bundle = loaded if isinstance(loaded, dict) and "model" in loaded else {
                "model": loaded,
                "metadata": {"model_name": MODEL_NAME, "model_version": MODEL_VERSION, "algorithm": ALGORITHM},
                "metrics": {},
            }
        return self._bundle

    def _fallback(self, description: str, business_category: str | None = None):
        text = normalize_text(description)
        scores = defaultdict(float)
        matches = defaultdict(list)
        for category, terms in KEYWORDS.items():
            for term, weight in terms.items():
                pattern = rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])"
                if re.search(pattern, text):
                    scores[category] += weight
                    matches[category].append(term)

        if not scores:
            return "OTHER_OPERATING_EXPENSE", 0.42, {"OTHER_OPERATING_EXPENSE": 0.42}, []

        ordered = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        category, top = ordered[0]
        second = ordered[1][1] if len(ordered) > 1 else 0.0
        margin = max(0.0, top - second)
        confidence = min(0.92, 0.55 + min(top, 6.0) * 0.045 + min(margin, 4.0) * 0.035)
        total = sum(scores.values()) or 1.0
        probabilities = {k: round(v / total, 4) for k, v in ordered[:5]}
        return category, confidence, probabilities, matches[category]

    def classify(self, *, description: str, amount: float | None = None, business_category: str | None = None) -> dict:
        description = str(description or "").strip()
        if len(description) < 2:
            raise ValueError("Expense description must contain at least 2 characters.")
        if amount is not None and float(amount) < 0:
            raise ValueError("Expense amount cannot be negative.")

        bundle = self._load()
        if bundle is not None:
            model = bundle["model"]
            text = build_model_text(description, business_category, amount)
            category = str(model.predict([text])[0]).upper()
            probabilities = {}
            confidence = 0.65
            if hasattr(model, "predict_proba"):
                values = model.predict_proba([text])[0]
                classes = [str(c).upper() for c in model.classes_]
                probabilities = {c: round(float(p), 4) for c, p in zip(classes, values)}
                confidence = float(max(values))
            metadata = bundle.get("metadata", {})
            method = "TRAINED_TFIDF_LOGISTIC_REGRESSION"
            model_name = metadata.get("model_name", MODEL_NAME)
            model_version = metadata.get("model_version", MODEL_VERSION)
            matched_keywords = []
        else:
            category, confidence, probabilities, matched_keywords = self._fallback(description, business_category)
            method = "DOMAIN_RULE_FALLBACK"
            model_name = "SMEGROW Expense Classification Fallback"
            model_version = "fallback-1.0"

        if category not in CATEGORIES:
            category = "OTHER_OPERATING_EXPENSE"
            confidence = min(confidence, 0.50)

        return {
            "category": category,
            "confidence": round(float(confidence), 4),
            "requires_confirmation": bool(confidence < CONFIRMATION_THRESHOLD),
            "method": method,
            "model_name": model_name,
            "model_version": model_version,
            "probabilities": probabilities,
            "matched_keywords": matched_keywords,
        }
