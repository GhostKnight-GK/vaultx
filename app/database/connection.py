"""MongoDB client and indexes."""

from flask import Flask, current_app
from pymongo import MongoClient


def init_app(app: Flask) -> None:
    client = MongoClient(app.config["MONGO_URI"], serverSelectionTimeoutMS=3000, tz_aware=True)
    app.extensions["mongo"] = client
    ready = {"indexes": False}

    @app.before_request
    def ensure_indexes():
        # Done on first request so the app still starts (and explains itself) if Mongo is down.
        if not ready["indexes"]:
            db = get_db()
            db.users.create_index("email", unique=True)
            db.users.create_index("username", unique=True)
            db.shares.create_index([("user_id", 1), ("created_at", -1)])
            db.shares.create_index([("status", 1), ("expires_at", 1)])
            db.recovery_tokens.create_index("token_hash", unique=True)
            db.recovery_tokens.create_index("expires_at", expireAfterSeconds=0)
            db.attempts.create_index("expires_at", expireAfterSeconds=0)
            db.security_logs.create_index([("user_id", 1), ("timestamp", -1)])
            ready["indexes"] = True


def get_db():
    return current_app.extensions["mongo"][current_app.config["MONGO_DB"]]
