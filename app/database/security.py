"""Recovery tokens, attempt counters and the security log."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from pymongo import ReturnDocument

from .connection import get_db


def count_attempt(key: str, window: timedelta) -> int:
    """Add one attempt to a fixed window and return the total in that window."""
    now = datetime.now(UTC)
    attempts = get_db().attempts
    attempts.delete_one({"_id": key, "expires_at": {"$lte": now}})
    record = attempts.find_one_and_update(
        {"_id": key},
        {"$inc": {"count": 1}, "$setOnInsert": {"expires_at": now + window}},
        upsert=True, return_document=ReturnDocument.AFTER,
    )
    return record["count"]


def clear_attempts(key: str) -> None:
    get_db().attempts.delete_one({"_id": key})


def replace_token(user_id: str, token_hash: str, lifetime: timedelta) -> None:
    tokens = get_db().recovery_tokens
    tokens.delete_many({"user_id": user_id})
    tokens.insert_one({
        "_id": uuid4().hex, "user_id": user_id, "token_hash": token_hash,
        "expires_at": datetime.now(UTC) + lifetime, "used": False,
    })


def _live(token_hash: str) -> dict:
    return {"token_hash": token_hash, "used": False, "expires_at": {"$gt": datetime.now(UTC)}}


def find_token(token_hash: str):
    return get_db().recovery_tokens.find_one(_live(token_hash))


def claim_token(token_hash: str):
    """Atomically mark a valid token used. Returns None if it was not claimable."""
    return get_db().recovery_tokens.find_one_and_update(_live(token_hash), {"$set": {"used": True}})


def log(user_id: str, event: str, ip: str, success: bool = True) -> None:
    get_db().security_logs.insert_one({
        "_id": uuid4().hex, "user_id": user_id, "event": event, "ip": ip,
        "timestamp": datetime.now(UTC), "status": "success" if success else "failure",
    })


def recent_events(user_id: str, limit: int = 10) -> list:
    return list(get_db().security_logs.find({"user_id": user_id}).sort("timestamp", -1).limit(limit))
