from email.message import EmailMessage
import smtplib

from app.core.smtp_service import smtp_delivery_service


class FakeSMTP:
    instances = []

    def __init__(self, host="", port=0, timeout=None, **kwargs):
        self._host = host
        self.calls = [("init", host, port, timeout)]
        FakeSMTP.instances.append(self)

    def ehlo(self):
        self.calls.append(("ehlo",))
        return 250, b"ok"

    def starttls(self, context=None):
        self.calls.append(("starttls", bool(context)))
        return 220, b"tls"

    def login(self, username, password):
        self.calls.append(("login", username, password))
        return 235, b"ok"

    def send_message(self, message):
        self.calls.append(("send_message", message["To"]))
        return {}

    def quit(self):
        self.calls.append(("quit",))
        raise smtplib.SMTPServerDisconnected("Server not connected")

    def close(self):
        self.calls.append(("close",))


class FakeSMTPSSL(FakeSMTP):
    def __init__(self, host="", port=0, timeout=None, context=None, **kwargs):
        super().__init__(host=host, port=port, timeout=timeout)
        self.calls[0] = ("init_ssl", host, port, timeout, bool(context))


def _message():
    msg = EmailMessage()
    msg["To"] = "receiver@example.com"
    msg.set_content("hello")
    return msg


def test_starttls_587_flow(monkeypatch):
    from app.core import smtp_service as module
    FakeSMTP.instances.clear()
    monkeypatch.setattr(module.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(module.settings, "SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setattr(module.settings, "SMTP_PORT", 587)
    monkeypatch.setattr(module.settings, "SMTP_USERNAME", "sender@example.com")
    monkeypatch.setattr(module.settings, "SMTP_PASSWORD", "app-password")
    monkeypatch.setattr(module.settings, "SMTP_FROM_EMAIL", "sender@example.com")
    monkeypatch.setattr(module.settings, "SMTP_USE_TLS", True)
    monkeypatch.setattr(module.settings, "SMTP_USE_SSL", False)

    smtp_delivery_service.send_message(_message())
    calls = FakeSMTP.instances[-1].calls
    assert ("init", "smtp.gmail.com", 587, 20) in calls
    assert ("starttls", True) in calls
    assert ("login", "sender@example.com", "app-password") in calls
    assert ("send_message", "receiver@example.com") in calls
    assert ("quit",) in calls
    assert ("close",) in calls


def test_implicit_ssl_465_flow(monkeypatch):
    from app.core import smtp_service as module
    FakeSMTP.instances.clear()
    monkeypatch.setattr(module.smtplib, "SMTP_SSL", FakeSMTPSSL)
    monkeypatch.setattr(module.settings, "SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setattr(module.settings, "SMTP_PORT", 465)
    monkeypatch.setattr(module.settings, "SMTP_USERNAME", "sender@example.com")
    monkeypatch.setattr(module.settings, "SMTP_PASSWORD", "app-password")
    monkeypatch.setattr(module.settings, "SMTP_FROM_EMAIL", "sender@example.com")
    monkeypatch.setattr(module.settings, "SMTP_USE_TLS", True)
    monkeypatch.setattr(module.settings, "SMTP_USE_SSL", False)

    smtp_delivery_service.send_message(_message())
    calls = FakeSMTP.instances[-1].calls
    assert ("init_ssl", "smtp.gmail.com", 465, 20, True) in calls
    assert not any(call[0] == "starttls" for call in calls)
    assert ("login", "sender@example.com", "app-password") in calls
    assert ("send_message", "receiver@example.com") in calls


def test_stage_specific_disconnect_error(monkeypatch):
    from app.core import smtp_service as module

    class DisconnectOnLogin(FakeSMTP):
        def login(self, username, password):
            raise smtplib.SMTPServerDisconnected("Server not connected")

    monkeypatch.setattr(module.smtplib, "SMTP", DisconnectOnLogin)
    monkeypatch.setattr(module.settings, "SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setattr(module.settings, "SMTP_PORT", 587)
    monkeypatch.setattr(module.settings, "SMTP_USERNAME", "sender@example.com")
    monkeypatch.setattr(module.settings, "SMTP_PASSWORD", "app-password")
    monkeypatch.setattr(module.settings, "SMTP_FROM_EMAIL", "sender@example.com")
    monkeypatch.setattr(module.settings, "SMTP_USE_TLS", True)
    monkeypatch.setattr(module.settings, "SMTP_USE_SSL", False)

    try:
        smtp_delivery_service.send_message(_message())
    except RuntimeError as exc:
        assert "SMTP LOGIN failed" in str(exc)
        assert "Server not connected" in str(exc)
    else:
        raise AssertionError("expected stage-specific SMTP error")


def test_missing_password_has_clear_error(monkeypatch):
    from app.core import smtp_service as module
    monkeypatch.setattr(module.settings, "SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setattr(module.settings, "SMTP_USERNAME", "sender@example.com")
    monkeypatch.setattr(module.settings, "SMTP_PASSWORD", "")
    monkeypatch.setattr(module.settings, "SMTP_FROM_EMAIL", "sender@example.com")

    try:
        smtp_delivery_service.send_message(_message())
    except RuntimeError as exc:
        assert "SMTP_PASSWORD" in str(exc)
    else:
        raise AssertionError("expected clear SMTP password configuration error")
