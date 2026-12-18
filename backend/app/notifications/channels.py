"""Delivery channels (polymorphic). `deliver` is the function the background worker runs."""
import logging
import smtplib
from abc import ABC, abstractmethod
from email.message import EmailMessage

import httpx

from app.core.config import get_settings

log = logging.getLogger("notifications")


class NotificationChannel(ABC):
    @abstractmethod
    def send(self, recipient: str, subject: str, body: str) -> None: ...


class ConsoleChannel(NotificationChannel):
    """Development only: writes messages (including OTP codes) to the log."""

    def __init__(self, label: str):
        self.label = label

    def send(self, recipient: str, subject: str, body: str) -> None:
        log.warning("[%s] to=%s subject=%s body=%s", self.label, recipient, subject, body)


class SmtpEmailChannel(NotificationChannel):
    def send(self, recipient: str, subject: str, body: str) -> None:
        s = get_settings()
        message = EmailMessage()
        message["From"], message["To"], message["Subject"] = s.SMTP_FROM, recipient, subject
        message.set_content(body)
        with smtplib.SMTP(s.SMTP_HOST, s.SMTP_PORT, timeout=15) as smtp:
            if s.SMTP_STARTTLS:
                smtp.starttls()
            if s.SMTP_USERNAME:
                smtp.login(s.SMTP_USERNAME, s.SMTP_PASSWORD)
            smtp.send_message(message)


class HttpSmsChannel(NotificationChannel):
    """Generic JSON SMS gateway. Adapt the payload to your provider."""

    def send(self, recipient: str, subject: str, body: str) -> None:
        s = get_settings()
        response = httpx.post(s.SMS_API_URL, timeout=15,
                              headers={"Authorization": f"Bearer {s.SMS_API_KEY}"},
                              json={"to": recipient, "message": body})
        response.raise_for_status()


def channel_for(kind: str) -> NotificationChannel:
    s = get_settings()
    if kind == "email":
        return SmtpEmailChannel() if s.EMAIL_BACKEND == "smtp" else ConsoleChannel("email")
    return HttpSmsChannel() if s.SMS_BACKEND == "http" else ConsoleChannel("sms")


def deliver(job: dict) -> None:
    channel_for(job["channel"]).send(job["to"], job["subject"], job["body"])
