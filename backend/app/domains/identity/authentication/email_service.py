import smtplib
from email.message import EmailMessage

from app.core.config import settings
from app.core.smtp_service import smtp_delivery_service


class EmailService:
    def _send(
        self,
        *,
        to_email: str,
        subject: str,
        text_body: str,
    ) -> None:
        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = settings.SMTP_FROM_EMAIL or settings.SMTP_USERNAME
        message["To"] = to_email
        message.set_content(text_body)
        smtp_delivery_service.send_message(message)

    def send_login_otp(
        self,
        *,
        to_email: str,
        otp: str,
        expires_in_minutes: int,
    ) -> None:
        self._send(
            to_email=to_email,
            subject="SMEGROW Login Verification Code",
            text_body=(
                "Your SMEGROW login verification code is:\n\n"
                f"{otp}\n\n"
                f"This code expires in {expires_in_minutes} minutes.\n\n"
                "If you did not request this login, ignore this email."
            ),
        )

    def send_password_reset_otp(
        self,
        *,
        to_email: str,
        otp: str,
        expires_in_minutes: int,
    ) -> None:
        self._send(
            to_email=to_email,
            subject="SMEGROW Password Reset Code",
            text_body=(
                "Your SMEGROW password reset verification code is:\n\n"
                f"{otp}\n\n"
                f"This code expires in {expires_in_minutes} minutes.\n\n"
                "If you did not request a password reset, ignore this email."
            ),
        )

    def send_employee_invitation(
        self,
        *,
        to_email: str,
        employee_name: str,
        business_name: str | None,
    ) -> None:
        business_label = business_name or "your business"
        self._send(
            to_email=to_email,
            subject="SMEGROW Employee Access Invitation",
            text_body=(
                f"Hello {employee_name},\n\n"
                f"You have been added to {business_label} in SMEGROW as an employee.\n\n"
                "Use the Email Verification sign-in option with this email address. "
                "SMEGROW will send a one-time login code to your inbox.\n\n"
                "If you were not expecting this invitation, contact the business owner."
            ),
        )

    def send_business_member_invitation(
        self,
        *,
        to_email: str,
        invitee_name: str,
        business_name: str,
        role: str,
        invitation_url: str,
        expires_in_days: int,
    ) -> None:
        self._send(
            to_email=to_email,
            subject=f"SMEGROW {role.title()} Invitation - {business_name}",
            text_body=(
                f"Hello {invitee_name},\n\n"
                f"You have been invited to join {business_name} in SMEGROW as a {role.title()}.\n\n"
                "Accept your secure invitation using the link below:\n"
                f"{invitation_url}\n\n"
                f"This invitation expires in {expires_in_days} days.\n\n"
                "After accepting, sign in using your email address. If you do not have a password, "
                "use SMEGROW Email Verification to receive a one-time sign-in code.\n\n"
                "If you were not expecting this invitation, ignore this email or contact the business owner."
            ),
        )


email_service = EmailService()
