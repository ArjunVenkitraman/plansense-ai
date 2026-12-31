"""Send one email. On your computer, Mailpit catches it: http://localhost:8025"""

import smtplib
from email.message import EmailMessage

from app.settings import Settings


def send_mail(settings: Settings, to: str, subject: str, body: str) -> None:
    message = EmailMessage()
    message["From"] = settings.mail_from
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
        server.send_message(message)
