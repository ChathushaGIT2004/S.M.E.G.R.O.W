from __future__ import annotations

from email.message import EmailMessage
import smtplib
import ssl

from app.core.config import settings


class SMTPDeliveryService:
    """Shared SMTP sender for OTP, invitations and document email delivery."""

    def send_message(self, message: EmailMessage) -> None:
        host = str(settings.SMTP_HOST or "").strip()
        port = int(settings.SMTP_PORT or 587)
        username = str(settings.SMTP_USERNAME or "").strip()
        password = str(settings.SMTP_PASSWORD or "")
        from_email = str(settings.SMTP_FROM_EMAIL or username or "").strip()
        use_tls = bool(getattr(settings, "SMTP_USE_TLS", True))
        use_ssl = bool(getattr(settings, "SMTP_USE_SSL", False)) or port == 465

        if not host:
            raise RuntimeError("SMTP_HOST is not configured.")
        if not from_email:
            raise RuntimeError("SMTP_FROM_EMAIL or SMTP_USERNAME is not configured.")
        if username and not password:
            raise RuntimeError("SMTP_PASSWORD is not configured for the SMTP username.")
        if use_ssl and use_tls and port != 465:
            raise RuntimeError("Use either SMTP_USE_SSL or SMTP_USE_TLS, not both.")

        if not message.get("From"):
            message["From"] = from_email

        smtp = None
        sent = False
        stage = "CONNECT"
        context = ssl.create_default_context()

        try:
            if use_ssl:
                stage = "CONNECT_SSL"
                smtp = smtplib.SMTP_SSL(host=host, port=port, timeout=20, context=context)
            else:
                stage = "CONNECT"
                smtp = smtplib.SMTP(host=host, port=port, timeout=20)

            stage = "EHLO"
            smtp.ehlo()

            if use_tls and not use_ssl:
                stage = "STARTTLS"
                smtp.starttls(context=context)
                stage = "EHLO_AFTER_TLS"
                smtp.ehlo()

            if username:
                stage = "LOGIN"
                smtp.login(username, password)

            stage = "SEND"
            refused = smtp.send_message(message)
            if refused:
                raise smtplib.SMTPRecipientsRefused(refused)
            sent = True

        except Exception as exc:
            # Preserve the original exception type in the chain, but make the
            # failing SMTP phase visible to API callers/logs.
            if isinstance(exc, RuntimeError) and str(exc).startswith("SMTP "):
                raise
            raise RuntimeError(f"SMTP {stage} failed: {exc}") from exc

        finally:
            if smtp is not None:
                try:
                    smtp.quit()
                except (smtplib.SMTPServerDisconnected, OSError):
                    # Some servers close immediately after accepting DATA.
                    # Never turn a successful send into a cleanup failure.
                    try:
                        smtp.close()
                    except Exception:
                        pass
                except Exception:
                    if not sent:
                        raise


smtp_delivery_service = SMTPDeliveryService()
