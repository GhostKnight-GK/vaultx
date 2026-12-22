import re
from datetime import UTC, datetime, timedelta

from conftest import PASSWORD, login, register


def test_registration_hashes_password(app, db):
    assert register(app.test_client()).status_code == 302
    user = db.users.find_one()
    assert user["password_hash"].startswith(b"$2b$")
    assert PASSWORD.encode() not in user["password_hash"]


def test_duplicate_email_and_weak_password_are_rejected(app, db):
    client = app.test_client()
    register(client)
    assert "email is already registered" in register(client).text
    assert register(client, "bob", password="short").status_code == 400
    assert db.users.count_documents({}) == 1


def test_login_by_username_or_email(app):
    client = app.test_client()
    register(client)
    assert login(client, password="wrong-password-1").status_code == 401
    assert login(client, "nobody").status_code == 401
    assert login(client, "ALICE@example.com").headers["Location"] == "/dashboard"
    assert client.get("/dashboard").status_code == 200


def test_lockout_after_five_failures(app, db):
    client = app.test_client()
    register(client)
    codes = [login(client, password="wrong-password-1").status_code for _ in range(5)]
    assert codes == [401] * 4 + [429]
    assert login(client).status_code == 429  # even the right password waits
    assert "temporarily locked" in app.config["OUTBOX_FILE"].read_text(encoding="utf-8")
    # A different address is not locked out.
    other = app.test_client()
    other.environ_base["REMOTE_ADDR"] = "10.0.0.9"
    assert login(other).status_code == 302


def test_logout_invalidates_copied_cookie(client):
    cookie = client.get_cookie("vaultx_session").value
    assert client.post("/logout").status_code == 302
    client.set_cookie("vaultx_session", cookie)
    assert client.get("/dashboard").status_code == 302


def _reset_link(app):
    text = app.config["OUTBOX_FILE"].read_text(encoding="utf-8")
    return re.findall(r"/reset_password/[\w-]+", text)[-1]


def test_recovery_link_is_single_use(app):
    client = app.test_client()
    register(client)
    client.post("/recover_account", data={"email": "alice@example.com"})
    link = _reset_link(app)
    new = {"password": "brand-new-pass-7", "confirm_password": "brand-new-pass-7"}
    assert client.post(link, data=new).headers["Location"] == "/login"
    assert client.post(link, data=new).headers["Location"] == "/recover_account"
    assert login(client).status_code == 401
    assert login(client, password="brand-new-pass-7").status_code == 302


def test_recovery_link_expires_and_unknown_email_looks_the_same(app, db):
    client = app.test_client()
    register(client)
    client.post("/recover_account", data={"email": "alice@example.com"})
    link = _reset_link(app)
    db.recovery_tokens.update_many({}, {"$set": {"expires_at": datetime.now(UTC) - timedelta(1)}})
    assert client.get(link).status_code == 302
    ask = lambda email: app.test_client().post("/recover_account", data={"email": email}).text  # noqa: E731
    known = ask("alice@example.com")
    unknown = ask("who@example.com")
    strip = lambda html: re.sub(r'name="csrf_token" value="[^"]+"', "", html)  # noqa: E731
    assert strip(known) == strip(unknown)


def test_password_change_and_security_headers(client):
    response = client.post("/settings", data={
        "action": "password", "current_password": PASSWORD,
        "password": "another-pass-99", "confirm_password": "another-pass-99",
    })
    assert response.status_code == 302
    page = client.get("/settings")
    assert page.status_code == 200
    assert "default-src 'self'" in page.headers["Content-Security-Policy"]
    assert page.headers["Cache-Control"] == "no-store"


def test_csrf_is_enforced(app, db):
    app.config["WTF_CSRF_ENABLED"] = True
    assert register(app.test_client()).status_code == 302
    assert db.users.count_documents({}) == 0
