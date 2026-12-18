from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Notification, User
from app.models.enums import NotificationCategory
from app.repositories.repositories import NotificationRepository


class NotificationService:
    SMS_CATEGORIES = {NotificationCategory.TRANSFER, NotificationCategory.WITHDRAWAL,
                      NotificationCategory.SECURITY}

    def __init__(self, db: Session):
        self.db = db
        self.repo = NotificationRepository(db)

    def notify(self, user: User, category: NotificationCategory, title: str, message: str) -> None:
        """Stores the in-app notification; email/SMS are queued when the transaction commits."""
        self.repo.add(Notification(user_id=user.id, category=category,
                                   title=title, message=message))
        subject = f"{get_settings().BANK_NAME}: {title}"
        outbox = self.db.info.setdefault("outbox", [])
        outbox.append({"channel": "email", "to": user.email, "subject": subject, "body": message})
        if category in self.SMS_CATEGORIES:
            outbox.append({"channel": "sms", "to": user.phone, "subject": subject, "body": message})

    def list_for(self, user_id: int) -> list[Notification]:
        return self.repo.list(Notification.user_id == user_id, limit=50)

    def unread_count(self, user_id: int) -> int:
        return self.repo.count(Notification.user_id == user_id, Notification.is_read.is_(False))

    def mark_all_read(self, user_id: int) -> None:
        for item in self.repo.list(Notification.user_id == user_id,
                                   Notification.is_read.is_(False), limit=500):
            item.is_read = True
        self.db.commit()
