"""Tests for GPLv3 About dialog, Forge-style accounts/roles/2FA/password rules, and notifications."""
from pathlib import Path
import time
import pytest
from fastapi.testclient import TestClient

from zilcho_subs import passwords, totp
from zilcho_subs.app import create_app


@pytest.fixture
def multi_client(tmp_path):
    root = tmp_path / "media"
    root.mkdir()
    (root / "movie.mkv").write_bytes(b"synthetic-video")
    app = create_app(tmp_path / "config", root, password=None, run_workers=False)
    with TestClient(app) as c:
        c.headers["Origin"] = "http://testserver"
        yield c


def _setup_super(c, username="owner", pw="SuperStrong#2026!", email="owner@example.com"):
    st = c.get("/api/auth/state").json()
    assert st["setup_needed"] is True
    code = (c.app.state.store.config / "setup-code.txt").read_text(encoding="utf-8").strip()
    r = c.post("/api/auth/setup", json={"code": code, "username": username, "password": pw, "email": email})
    assert r.status_code == 200, r.text
    assert not (c.app.state.store.config / "setup-code.txt").exists()
    return r


def test_gplv3_license_and_about_endpoint(multi_client):
    r = multi_client.get("/api/about")
    assert r.status_code == 200
    info = r.json()
    assert info["name"] == "Zilcho Subs"
    assert "GPL-3.0-or-later" in info["license"]
    assert "GNU GENERAL PUBLIC LICENSE" in info["license_text"]
    assert "Zilcho Labs" in info["summary"]


def test_password_rules_and_strength():
    assert passwords.problem("short1!", "bob")
    assert passwords.problem("alllowercase1!", "bob")
    assert passwords.problem("ALLUPPERCASE1!", "bob")
    assert passwords.problem("NoNumberHere!", "bob")
    assert passwords.problem("NoSymbolHere12", "bob")
    assert passwords.problem("BobSuperPass1!", "bob")
    assert passwords.problem("Password123!", "alice")
    assert passwords.problem("ValidPass1!", "alice") == ""
    assert passwords.strength("ValidPass1!", "alice") == "ok"
    assert passwords.strength("StrongPass12!", "alice") == "strong"
    assert passwords.strength("SuperStrongPass123!", "alice") == "super"
    temp = passwords.temporary()
    assert passwords.problem(temp, "alice") == ""


def test_setup_roles_rbac_and_people_lifecycle(multi_client):
    # Legacy /api/login is disabled in real multi-user mode
    assert multi_client.post("/api/login", json={"password": "anything123456"}).status_code == 410
    assert multi_client.get("/api/state").status_code == 401

    _setup_super(multi_client)
    st = multi_client.get("/api/auth/state").json()
    assert st["signed_in"] is True and st["user"]["role"] == "super"

    # Super admin adds a regular user
    added = multi_client.post("/api/people", json={
        "username": "alex", "name": "Alex", "role": "user", "email": "alex@example.com", "show": True
    })
    assert added.status_code == 200, added.text
    temp_pw = added.json()["password"]
    alex_id = added.json()["person"]["id"]

    # Super admin adds an admin
    added_admin = multi_client.post("/api/people", json={
        "username": "dana", "name": "Dana", "role": "admin", "email": "dana@example.com", "show": True
    })
    assert added_admin.status_code == 200
    dana_temp = added_admin.json()["password"]

    # Sign in as Alex (must change temporary password before accessing app)
    with TestClient(multi_client.app) as c_user:
        c_user.headers["Origin"] = "http://testserver"
        r = c_user.post("/api/auth/sign-in", json={"username": "alex", "password": temp_pw})
        assert r.status_code == 200 and r.json()["must_change"] is True
        assert c_user.get("/api/state").status_code == 403
        assert c_user.post("/api/me/password", json={"current": "", "new": "SkylinePass#2026"}).status_code == 200
        # User can browse & queue jobs, but CANNOT change settings or manage people
        assert c_user.get("/api/state").status_code == 200
        assert c_user.post("/api/jobs", json={"path": "movie.mkv"}).status_code == 200
        assert c_user.post("/api/settings", json={}).status_code == 403
        assert c_user.get("/api/people").status_code == 403
        assert c_user.get("/api/notify").status_code == 403

    # Sign in as Admin Dana: can manage people & settings, CANNOT change web address or email setup (super only)
    with TestClient(multi_client.app) as c_admin:
        c_admin.headers["Origin"] = "http://testserver"
        assert c_admin.post("/api/auth/sign-in", json={"username": "dana", "password": dana_temp}).status_code == 200
        assert c_admin.post("/api/me/password", json={"current": "", "new": "HarborPass#2026"}).status_code == 200
        assert c_admin.get("/api/people").status_code == 200
        assert c_admin.put("/api/address", json={"address": "https://subs.example.com"}).status_code == 403
        assert c_admin.put("/api/notify/email", json={"host": "smtp.example.com", "port": 587, "username": "a@b.c", "password": "pw", "from": ""}).status_code == 403

    # Super admin removes Alex
    assert multi_client.delete(f"/api/people/{alex_id}").status_code == 200


def test_totp_two_step_and_backup_codes(multi_client):
    _setup_super(multi_client)
    started = multi_client.post("/api/me/codes/start", json={"password": "SuperStrong#2026!"})
    assert started.status_code == 200
    secret = started.json()["secret"]
    assert "<svg" in started.json()["qr"]
    code = totp.code_at(secret, time.time())
    confirmed = multi_client.post("/api/me/codes/confirm", json={"code": code})
    assert confirmed.status_code == 200
    backups = confirmed.json()["backup"]
    assert len(backups) == 8

    # Sign out, then sign in using backup code
    assert multi_client.post("/api/auth/sign-out", json={}).status_code == 200
    r = multi_client.post("/api/auth/sign-in", json={"username": "owner", "password": "SuperStrong#2026!"})
    assert r.status_code == 200 and r.json()["needs_code"] is True
    assert multi_client.get("/api/state").status_code == 401
    r2 = multi_client.post("/api/auth/code", json={"code": backups[0]})
    assert r2.status_code == 200
    assert multi_client.get("/api/state").status_code == 200


def test_notifications_email_recipients_and_outbox(multi_client):
    _setup_super(multi_client)
    sent = []
    multi_client.app.state.notify._mail = lambda cfg, to, title, body: sent.append(("email", to, title, body))
    multi_client.app.state.notify._service = lambda url, title, body: sent.append(("service", url, title, body))

    r = multi_client.put("/api/notify/email", json={
        "host": "smtp.example.com", "port": 587, "username": "alerts@example.com",
        "password": "app-password-secret", "from": "alerts@example.com"
    })
    assert r.status_code == 200
    assert r.json()["email"]["has_password"] is True
    assert "app-password-secret" not in r.text

    r_test = multi_client.post("/api/notify/email/test", json={})
    assert r_test.status_code == 200 and sent[-1][0] == "email"

    r_rec = multi_client.post("/api/notify/recipients", json={
        "name": "Ops ntfy", "kind": "service", "address": "ntfys://ntfy.sh/zilcho-test-topic",
        "enabled": True, "events": ["ready", "failed", "finished"]
    })
    assert r_rec.status_code == 200
    rid = r_rec.json()["id"]
    # Secret service URL is never returned in settings
    assert "zilcho-test-topic" not in r_rec.text

    # Publish & deliver
    multi_client.app.state.notify.publish("ready", "Subtitles ready", "Done for movie.mkv")
    multi_client.app.state.notify.deliver_due()
    assert any(kind == "service" and title == "Subtitles ready" for kind, _t, title, _b in sent)

    # Super admin web address + forgot password
    assert multi_client.put("/api/address", json={"address": "https://subs.example.com"}).status_code == 200
    assert multi_client.get("/api/auth/state").json()["forgot_available"] is True
    assert multi_client.delete(f"/api/notify/recipients/{rid}").status_code == 200
