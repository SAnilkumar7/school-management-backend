from abc import ABC, abstractmethod
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import requests
from core.config import settings

class EmailService(ABC):
    @abstractmethod
    async def send_otp_email(self, to_email: str, otp_code: str) -> bool:
        pass

class ConsoleEmailService(EmailService):
    async def send_otp_email(self, to_email: str, otp_code: str) -> bool:
        print(f"\n=======================================================")
        print(f" [EMAIL DISPATCH - CONSOLE/DEV MODE]")
        print(f" To: {to_email}")
        print(f" Subject: Your AcademiaPro Verification Code")
        print(f" 6-Digit OTP Code: {otp_code} (Valid for 10 minutes)")
        print(f"=======================================================\n")
        return True

class BrevoEmailService(EmailService):
    async def send_otp_email(self, to_email: str, otp_code: str) -> bool:
        if not settings.BREVO_API_KEY:
            return False
        url = "https://api.brevo.com/v3/smtp/email"
        headers = {
            "api-key": settings.BREVO_API_KEY,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        payload = {
            "sender": {"name": settings.SMTP_FROM_NAME, "email": settings.SMTP_FROM_EMAIL},
            "to": [{"email": to_email}],
            "subject": "Your AcademiaPro Verification Code",
            "htmlContent": f"<h3>Welcome to AcademiaPro</h3><p>Your one-time email verification code is: <strong>{otp_code}</strong>. This code will expire in 10 minutes.</p>",
        }
        res = requests.post(url, headers=headers, json=payload, timeout=10)
        return res.status_code in [200, 201]

class ResendEmailService(EmailService):
    async def send_otp_email(self, to_email: str, otp_code: str) -> bool:
        if not settings.RESEND_API_KEY:
            return False
        url = "https://api.resend.com/emails"
        headers = {
            "Authorization": f"Bearer {settings.RESEND_API_KEY}",
            "Content-Type": "application/json",
        }
        payload = {
            "from": f"{settings.SMTP_FROM_NAME} <{settings.SMTP_FROM_EMAIL}>",
            "to": [to_email],
            "subject": "Your AcademiaPro Verification Code",
            "html": f"<p>Your 6-digit registration OTP code is: <strong>{otp_code}</strong> (Expires in 10m).</p>",
        }
        res = requests.post(url, headers=headers, json=payload, timeout=10)
        return res.status_code in [200, 201]

class SmtpEmailService(EmailService):
    async def send_otp_email(self, to_email: str, otp_code: str) -> bool:
        if not settings.SMTP_HOST or not settings.SMTP_USER or not settings.SMTP_PASSWORD:
            return False
        msg = MIMEMultipart()
        msg["From"] = f"{settings.SMTP_FROM_NAME} <{settings.SMTP_FROM_EMAIL}>"
        msg["To"] = to_email
        msg["Subject"] = "Your AcademiaPro Verification Code"
        body = f"Your AcademiaPro 6-digit verification code is: {otp_code}\nThis code is active for 10 minutes."
        msg.attach(MIMEText(body, "plain"))

        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
            server.starttls()
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)
        return True

def get_email_service() -> EmailService:
    provider = settings.EMAIL_SERVICE_PROVIDER.lower()
    if provider == "brevo" and settings.BREVO_API_KEY:
        return BrevoEmailService()
    elif provider == "resend" and settings.RESEND_API_KEY:
        return ResendEmailService()
    elif provider == "smtp" and settings.SMTP_HOST:
        return SmtpEmailService()
    return ConsoleEmailService()
