from app.integrations.ml_client import MLClient


def test_expense_classification_uses_expected_ml_route(monkeypatch):
    client = MLClient(base_url="http://ml.test")
    captured = {}

    def fake_post(path, payload):
        captured["path"] = path
        captured["payload"] = payload
        return {"category": "UTILITIES", "confidence": 0.9}

    monkeypatch.setattr(client, "_post", fake_post)
    out = client.expense_classification(description="Electricity bill", amount=1000)

    assert captured["path"] == "/analysis/expense-classification"
    assert captured["payload"]["description"] == "Electricity bill"
    assert out["category"] == "UTILITIES"
