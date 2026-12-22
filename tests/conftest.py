"""Tests run against a throwaway MongoDB database and temporary folders."""

import base64
from io import BytesIO
from uuid import uuid4

import pytest

from app import create_app
from app.database.connection import get_db

PASSWORD = "correct-horse-42"  # test-only value


@pytest.fixture
def app(tmp_path):
    name = f"vaultx_test_{uuid4().hex[:12]}"
    application = create_app({
        "TESTING": True, "WTF_CSRF_ENABLED": False, "SECRET_KEY": "t" * 40, "MONGO_DB": name,
        "OUTBOX_FILE": tmp_path / "outbox.log", "SMTP_HOST": "", "MAX_FILE_BYTES": 4096,
        "MAX_CONTENT_LENGTH": 1024 * 1024, "QUOTA_BYTES": 10_000,
    })
    yield application
    application.extensions["mongo"].drop_database(name)


@pytest.fixture
def db(app):
    with app.app_context():
        yield get_db()


def register(client, username="alice", password=PASSWORD):
    return client.post("/signup", data={
        "full_name": "Alice Example", "email": f"{username}@example.com", "username": username,
        "password": password, "confirm_password": password,
    })


def login(client, identifier="alice", password=PASSWORD):
    return client.post("/login", data={"identifier": identifier, "password": password})


META = base64.b64encode(b"m" * 60).decode()
CIPHERTEXT = b"c" * 200  # stands in for what the browser encrypts


def share(client, data=CIPHERTEXT, **fields):
    form = {"meta": META, "expires": "1d", "max_downloads": "5", "passphrase": "0", **fields}
    return client.post("/api/shares", data={**form, "blob": (BytesIO(data), "blob")},
                       headers={"Accept": "application/json"})


@pytest.fixture
def client(app):
    """A signed-in user."""
    client = app.test_client()
    register(client)
    login(client)
    return client
