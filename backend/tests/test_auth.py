import pyotp
from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import API, OUTBOX, PASSWORD, Actor, last_code, register


def test_unverified_email_cannot_sign_in():
    client = TestClient(app)
    client.post(f"{API}/auth/register", json={"full_name": "New User", "email": "n@example.com",
                                             "phone": "9111111111", "password": PASSWORD})
    r = client.post(f"{API}/auth/login", json={"email": "n@example.com", "password": PASSWORD})
    assert r.status_code == 403


def test_refresh_rotates_requires_csrf_and_detects_reuse():
    register("a@example.com", "9111111112")
    me = Actor("a@example.com")
    stolen, csrf = me.client.cookies["refresh_token"], me.client.cookies["csrf_token"]

    assert me.client.post(f"{API}/auth/refresh").status_code == 403  # no CSRF header
    r = me.client.post(f"{API}/auth/refresh", headers={"X-CSRF-Token": csrf})
    assert r.status_code == 200
    assert me.client.cookies["refresh_token"] != stolen

    thief = TestClient(app, cookies={"refresh_token": stolen, "csrf_token": csrf})
    assert thief.post(f"{API}/auth/refresh", headers={"X-CSRF-Token": csrf}).status_code == 401
    assert me.get("/me").status_code == 401  # the whole session was ended


def test_logout_revokes_the_access_token():
    register("a@example.com", "9111111112")
    me = Actor("a@example.com")
    me.ok(me.post("/auth/logout"))
    assert me.get("/me").status_code == 401


def test_lockout_after_repeated_failures():
    register("a@example.com", "9111111112")
    client = TestClient(app)
    for _ in range(5):
        r = client.post(f"{API}/auth/login",
                        json={"email": "a@example.com", "password": "wrong"})
        assert r.status_code == 401
    r = client.post(f"{API}/auth/login", json={"email": "a@example.com", "password": PASSWORD})
    assert r.status_code == 401


def test_password_reset_code_is_single_use():
    register("a@example.com", "9111111112")
    old = Actor("a@example.com")
    client = TestClient(app)
    client.post(f"{API}/auth/forgot-password", json={"email": "a@example.com"})
    body = {"email": "a@example.com", "code": last_code(), "new_password": "An0therStrongPass"}
    assert client.post(f"{API}/auth/reset-password", json=body).status_code == 200
    assert client.post(f"{API}/auth/reset-password", json=body).status_code == 401
    assert old.get("/me").status_code == 401
    Actor("a@example.com", "An0therStrongPass")


def test_two_factor_login():
    register("a@example.com", "9111111112")
    me = Actor("a@example.com")
    secret = me.ok(me.post("/auth/2fa/setup"))["secret"]
    totp = pyotp.TOTP(secret)
    me.ok(me.post("/auth/2fa/enable", {"code": totp.now()}))

    client = TestClient(app)
    r = client.post(f"{API}/auth/login", json={"email": "a@example.com", "password": PASSWORD})
    assert r.json()["mfa_required"] and r.json()["access_token"] is None
    token = r.json()["mfa_token"]
    assert client.get(f"{API}/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401
    replay = client.post(f"{API}/auth/login/2fa", json={"mfa_token": token, "code": totp.now()})
    assert replay.status_code == 401  # the code used to enable 2FA cannot be replayed


def test_new_device_raises_security_alert():
    register("a@example.com", "9111111112")
    Actor("a@example.com")
    OUTBOX.clear()
    TestClient(app).post(f"{API}/auth/login", headers={"User-Agent": "Other/1.0"},
                         json={"email": "a@example.com", "password": PASSWORD})
    assert any("New device" in job["subject"] for job in OUTBOX)


def test_new_codes_are_capped_per_user():
    register("a@example.com", "9111111112")
    OUTBOX.clear()
    client = TestClient(app)
    for _ in range(8):
        r = client.post(f"{API}/auth/forgot-password", json={"email": "a@example.com"})
        assert r.status_code == 200
    assert len(OUTBOX) == 5
