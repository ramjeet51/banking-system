"""Integration tests run against real PostgreSQL and Redis.

Set TEST_DATABASE_URL and TEST_REDIS_URL to throwaway instances: they are wiped.
"""
import os
import re
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
env = {k: v or "" for k, v in dotenv_values(ROOT / ".env.example").items()}
env.update(
    DATABASE_URL=os.environ["TEST_DATABASE_URL"], REDIS_URL=os.environ["TEST_REDIS_URL"],
    JWT_SECRET="t" * 64, CSRF_SECRET="c" * 64,
    FIELD_ENCRYPTION_KEYS=Fernet.generate_key().decode(), BCRYPT_ROUNDS="4",
    TASKS_EAGER="true", RATE_LIMIT_PER_MINUTE="100000", AUTH_RATE_LIMIT_PER_MINUTE="100000",
    UPLOAD_DIR="/tmp/bank-test-uploads", FRAUD_VELOCITY_COUNT="1000",
)
os.environ.update(env)

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.redis import get_redis  # noqa: E402
from app.database.base import Base  # noqa: E402
from app.database.session import get_engine, get_sessionmaker  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Admin, Employee  # noqa: E402
from app.core.security import PasswordHasher  # noqa: E402
from app.notifications import channels  # noqa: E402

PASSWORD = "Sup3rSecretPass"
OUTBOX: list[dict] = []
API = "/api/v1"


@pytest.fixture(scope="session", autouse=True)
def schema():
    with get_engine().begin() as c:
        c.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "alembic"))
    command.upgrade(cfg, "head")


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    with get_engine().begin() as c:
        tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
        c.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    get_redis().flushdb()
    OUTBOX.clear()
    monkeypatch.setattr(channels, "deliver", OUTBOX.append)


def last_code() -> str:
    for job in reversed(OUTBOX):
        if job["subject"] == "Your verification code":
            return re.search(r"code is (\d+)", job["body"]).group(1)
    raise AssertionError("no code was sent")


class Actor:
    """A signed-in user with its own cookie jar."""

    def __init__(self, email: str, password: str = PASSWORD):
        self.client = TestClient(app)
        response = self.client.post(f"{API}/auth/login",
                                    json={"email": email, "password": password})
        assert response.status_code == 200, response.text
        self.headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
        self.user = response.json()["user"]

    def get(self, path, **kw):
        return self.client.get(API + path, headers=self.headers, **kw)

    def post(self, path, json=None, key=None, **kw):
        headers = self.headers | ({"Idempotency-Key": key} if key else {})
        return self.client.post(API + path, json=json, headers=headers, **kw)

    def ok(self, response):
        assert response.status_code < 300, response.text
        return response.json()


def make_staff(cls, email: str, phone: str) -> Actor:
    with get_sessionmaker()() as db:
        db.add(cls(full_name=cls.__name__, email=email, phone=phone, email_verified=True,
                   password_hash=PasswordHasher.hash(PASSWORD)))
        db.commit()
    return Actor(email)


def register(email: str, phone: str) -> None:
    client = TestClient(app)
    r = client.post(f"{API}/auth/register", json={
        "full_name": "Asha Verma", "email": email, "phone": phone, "password": PASSWORD})
    assert r.status_code == 201, r.text
    r = client.post(f"{API}/auth/verify-email", json={"email": email, "code": last_code()})
    assert r.status_code == 200, r.text


def make_customer(staff: Actor, email: str, phone: str, balance: str = "0"):
    """A KYC-verified customer with one approved savings account."""
    register(email, phone)
    me = Actor(email)
    me.ok(me.client.post(f"{API}/documents", headers=me.headers, data={"kind": "identity"},
                         files={"file": ("id.pdf", b"%PDF-1.4 test", "application/pdf")}))
    me.ok(me.post("/kyc", {"dob": "1990-05-01", "address": "12 MG Road, Pune 411001",
                           "national_id": "ABCDE1234F"}))
    staff.ok(staff.post(f"/staff/customers/{me.user['id']}/kyc", {"approve": True}))
    account = me.ok(me.post("/accounts", {"account_type": "savings"}))
    staff.ok(staff.post(f"/staff/accounts/{account['id']}/decision", {"approve": True}))
    if balance != "0":
        me.ok(me.post("/transactions/deposit", {"account_id": account["id"], "amount": balance}))
    return me, account


@pytest.fixture
def employee() -> Actor:
    return make_staff(Employee, "staff@example.com", "9000000001")


@pytest.fixture
def admin() -> Actor:
    return make_staff(Admin, "boss@example.com", "9000000002")
