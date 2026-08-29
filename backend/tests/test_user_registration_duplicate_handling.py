from types import SimpleNamespace

import pytest

from app.domains.identity.users.schema import UserCreate
from app.domains.identity.users.service import UserService
import app.domains.identity.users.service as user_service_module


def _payload(**overrides):
    data = {
        "name": "  Test User  ",
        "email": "  NewUser@Example.COM  ",
        "nic": "  NIC-100  ",
        "status": "ACTIVE",
    }
    data.update(overrides)
    return UserCreate(**data)


def test_create_rejects_duplicate_email(monkeypatch):
    fake_repo = SimpleNamespace(
        get_by_email=lambda db, email: object(),
        get_by_nic=lambda db, nic: None,
        create=lambda db, payload: None,
    )
    monkeypatch.setattr(user_service_module, "repository", fake_repo)

    with pytest.raises(ValueError, match="already exists with this email"):
        UserService().create(object(), _payload())


def test_create_rejects_duplicate_nic(monkeypatch):
    fake_repo = SimpleNamespace(
        get_by_email=lambda db, email: None,
        get_by_nic=lambda db, nic: object(),
        create=lambda db, payload: None,
    )
    monkeypatch.setattr(user_service_module, "repository", fake_repo)

    with pytest.raises(ValueError, match="already exists with this NIC"):
        UserService().create(object(), _payload())


def test_create_normalizes_registration_fields(monkeypatch):
    captured = {}

    def create(db, payload):
        captured.update(payload.model_dump())
        return object()

    fake_repo = SimpleNamespace(
        get_by_email=lambda db, email: None,
        get_by_nic=lambda db, nic: None,
        create=create,
    )
    monkeypatch.setattr(user_service_module, "repository", fake_repo)

    UserService().create(object(), _payload())

    assert captured["name"] == "Test User"
    assert captured["email"] == "newuser@example.com"
    assert captured["nic"] == "NIC-100"
