"""Create the first administrator from ADMIN_EMAIL / ADMIN_PASSWORD: `python -m app.seed`."""
from app.core.config import get_settings
from app.core.security import PasswordHasher
from app.database.session import get_sessionmaker
from app.models import Admin
from app.repositories.repositories import UserRepository


def main() -> None:
    s = get_settings()
    with get_sessionmaker()() as db:
        if UserRepository(db).by_email(s.ADMIN_EMAIL):
            print("Admin already exists")
            return
        if len(s.ADMIN_PASSWORD) < 12:
            raise SystemExit("ADMIN_PASSWORD must be at least 12 characters")
        db.add(Admin(full_name="Administrator", email=s.ADMIN_EMAIL.lower(), phone="0000000000",
                     password_hash=PasswordHasher.hash(s.ADMIN_PASSWORD), email_verified=True))
        db.commit()
        print(f"Admin {s.ADMIN_EMAIL} created")


if __name__ == "__main__":
    main()
