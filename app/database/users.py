"""User records."""

from datetime import UTC, datetime
from uuid import uuid4

from .connection import get_db


def create(full_name: str, email: str, username: str, password_hash: bytes) -> str:
    user_id = uuid4().hex
    get_db().users.insert_one({
        "_id": user_id, "full_name": full_name, "email": email, "username": username,
        "password_hash": password_hash, "created_at": datetime.now(UTC),
        "account_status": "active", "session_version": 0,
    })
    return user_id


def get(user_id: str):
    return get_db().users.find_one({"_id": user_id})


def find_by_identifier(identifier: str):
    field = "email" if "@" in identifier else "username"
    return get_db().users.find_one({field: identifier})


def update_name(user_id: str, full_name: str) -> None:
    get_db().users.update_one({"_id": user_id}, {"$set": {"full_name": full_name}})


def set_password(user_id: str, password_hash: bytes) -> None:
    """Store a new hash and sign out every existing session."""
    get_db().users.update_one(
        {"_id": user_id},
        {"$set": {"password_hash": password_hash}, "$inc": {"session_version": 1}},
    )


def end_sessions(user_id: str) -> None:
    get_db().users.update_one({"_id": user_id}, {"$inc": {"session_version": 1}})
