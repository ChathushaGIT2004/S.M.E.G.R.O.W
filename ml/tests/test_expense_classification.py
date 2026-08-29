from pathlib import Path

from ml.models.finance.m14_expense_classification.service import ExpenseClassificationService


def service_without_artifact():
    return ExpenseClassificationService(model_file=Path('/tmp/definitely_missing_m14.joblib'))


def test_expense_fallback_classifies_utilities():
    out = service_without_artifact().classify(
        description="Paid CEB electricity bill for the shop",
        amount=18500,
        business_category="FOOD_GROCERIES",
    )
    assert out["category"] == "UTILITIES"
    assert 0 <= out["confidence"] <= 1
    assert out["method"] == "DOMAIN_RULE_FALLBACK"


def test_expense_fallback_classifies_transport():
    out = service_without_artifact().classify(
        description="Diesel and lorry hire for supplier delivery",
        amount=7200,
    )
    assert out["category"] == "TRANSPORTATION"


def test_expense_fallback_unknown_requires_confirmation():
    out = service_without_artifact().classify(description="miscellaneous payment", amount=2500)
    assert out["category"] == "OTHER_OPERATING_EXPENSE"
    assert out["requires_confirmation"] is True


def test_expense_rejects_blank_description():
    try:
        service_without_artifact().classify(description=" ")
        assert False, "Expected ValueError"
    except ValueError:
        assert True
