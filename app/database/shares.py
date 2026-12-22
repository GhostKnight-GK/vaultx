"""Shared files. The server only ever holds ciphertext (GridFS) and opaque metadata."""

import secrets
import time
from datetime import UTC, datetime

from gridfs import GridFS
from pymongo import ReturnDocument

from .connection import get_db

HISTORY = 20
_last_purge = 0.0


def _blobs() -> GridFS:
    return GridFS(get_db())


def _event(kind: str) -> dict:
    return {"events": {"$each": [{"type": kind, "at": datetime.now(UTC)}], "$slice": -HISTORY}}


def create(user_id: str, ciphertext: bytes, meta: str, has_passphrase: bool,
           max_downloads: int, lifetime) -> dict:
    now = datetime.now(UTC)
    record = {
        "_id": secrets.token_urlsafe(16), "user_id": user_id, "size": len(ciphertext), "meta": meta,
        "has_passphrase": has_passphrase, "max_downloads": max_downloads, "downloads": 0,
        "views": 0, "created_at": now, "expires_at": now + lifetime, "status": "active", "events": [],
    }
    _blobs().put(ciphertext, _id=record["_id"])
    try:
        get_db().shares.insert_one(record)
    except Exception:
        _blobs().delete(record["_id"])
        raise
    return record


def get(share_id: str):
    return get_db().shares.find_one({"_id": share_id})


def list_for(user_id: str) -> list:
    return list(get_db().shares.find({"user_id": user_id}).sort("created_at", -1).limit(100))


def stored_bytes(user_id: str) -> int:
    active = get_db().shares.find({"user_id": user_id, "status": "active"}, {"size": 1})
    return sum(share["size"] for share in active)


def record_view(share_id: str) -> None:
    get_db().shares.update_one(
        {"_id": share_id, "status": "active"}, {"$inc": {"views": 1}, "$push": _event("opened")}
    )


def claim_download(share_id: str) -> bytes | None:
    """Atomically use one download. The last one also destroys the ciphertext."""
    share = get_db().shares.find_one_and_update(
        {"_id": share_id, "status": "active", "expires_at": {"$gt": datetime.now(UTC)},
         "$expr": {"$lt": ["$downloads", "$max_downloads"]}},
        {"$inc": {"downloads": 1}, "$push": _event("downloaded")},
        return_document=ReturnDocument.AFTER,
    )
    if not share:
        return None
    data = _blobs().get(share_id).read()
    if share["downloads"] >= share["max_downloads"]:
        end(share_id, "used")
    return data


def end(share_id: str, status: str, user_id: str | None = None) -> bool:
    """Stop a share and destroy its ciphertext."""
    query = {"_id": share_id, "status": "active"}
    if user_id:
        query["user_id"] = user_id
    changed = get_db().shares.update_one(query, {"$set": {"status": status}}).modified_count == 1
    if changed:
        _blobs().delete(share_id)
    return changed


def forget(share_id: str, user_id: str) -> bool:
    """Remove an ended share from the owner's history."""
    query = {"_id": share_id, "user_id": user_id, "status": {"$ne": "active"}}
    return get_db().shares.delete_one(query).deleted_count == 1


def purge_expired() -> None:
    query = {"status": "active", "expires_at": {"$lte": datetime.now(UTC)}}
    for share in list(get_db().shares.find(query, {"_id": 1})):
        end(share["_id"], "expired")


def purge_if_due(interval: int = 60) -> None:
    global _last_purge
    if time.monotonic() - _last_purge > interval:
        _last_purge = time.monotonic()
        purge_expired()
