"""Password hashing, sessions and login throttling."""

from datetime import timedelta

import bcrypt
from flask import request, session

from ..database import security, users

LOCK_WINDOW = timedelta(minutes=15)
MAX_PER_ACCOUNT = 5  # per account and address, so strangers cannot lock the owner out
MAX_PER_ADDRESS = 30
_DUMMY_HASH = bcrypt.hashpw(b"timing-equaliser", bcrypt.gensalt())


def client_ip() -> str:
    return request.remote_addr or "unknown"


def hash_password(password: str) -> bytes:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt())


def verify_password(password: str, password_hash: bytes | None) -> bool:
    encoded = password.encode()
    if len(encoded) > 72:
        return False
    # Always run bcrypt so unknown accounts take as long as wrong passwords.
    matches = bcrypt.checkpw(encoded, password_hash or _DUMMY_HASH)
    return matches and password_hash is not None


def throttled(action: str, limit: int, window: timedelta = LOCK_WINDOW) -> bool:
    return security.count_attempt(f"{action}:{client_ip()}", window) > limit


def attempt_login(identifier: str, password: str):
    """Return (user, None) on success or (None, reason) with reason 'locked' or 'invalid'."""
    user = users.find_by_identifier(identifier)
    account = user["_id"] if user else identifier
    account_key = f"login:{account}:{client_ip()}"
    if throttled("login-address", MAX_PER_ADDRESS):
        return None, "locked"
    count = security.count_attempt(account_key, LOCK_WINDOW)
    if count > MAX_PER_ACCOUNT:
        return None, "locked"
    if verify_password(password, user["password_hash"] if user else None):
        security.clear_attempts(account_key)
        return user, None
    if user:
        security.log(user["_id"], "LOGIN_FAILED", client_ip(), success=False)
        if count == MAX_PER_ACCOUNT:
            security.log(user["_id"], "LOGIN_LOCKED", client_ip(), success=False)
            return user, "locked"
    return None, "invalid" if count < MAX_PER_ACCOUNT else "locked"


def start_session(user: dict) -> None:
    session.clear()
    session.permanent = True
    session["user_id"] = user["_id"]
    session["version"] = user["session_version"]


def current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    user = users.get(user_id)
    if not user or user["session_version"] != session.get("version"):
        session.clear()
        return None
    return user
