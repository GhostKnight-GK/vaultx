"""Creating, watching and receiving shares."""

import base64
import binascii
from datetime import UTC, datetime, timedelta
from io import BytesIO

from flask import Blueprint, abort, current_app, g, jsonify, render_template, request, send_file

from ..database import security, shares
from ..middleware.auth_required import login_required
from ..services.authentication import client_ip, throttled
from ..services.validation import human_size

bp = Blueprint("shares", __name__)

LIFETIMES = {"1h": timedelta(hours=1), "1d": timedelta(days=1), "7d": timedelta(days=7)}
DOWNLOAD_LIMITS = {1, 5, 20}
OVERHEAD = 28  # AES-GCM: 12-byte IV and 16-byte tag
MAX_META = 2000
ENDED = {
    "revoked": "The sender cancelled this link.",
    "expired": "This link has expired.",
    "used": "This link has reached its download limit.",
}


@bp.before_app_request
def purge():
    if request.endpoint != "static":
        shares.purge_if_due()


def _public(share: dict) -> dict:
    """What the owner's dashboard shows."""
    return {
        "id": share["_id"], "meta": share["meta"], "size": share["size"] - OVERHEAD,
        "status": share["status"], "views": share["views"], "downloads": share["downloads"],
        "max_downloads": share["max_downloads"], "has_passphrase": share["has_passphrase"],
        "expires_at": share["expires_at"].isoformat(),
        "events": [{"type": e["type"], "at": e["at"].isoformat()} for e in share["events"]],
    }


def _valid_meta(meta: str) -> bool:
    if not 0 < len(meta) <= MAX_META:
        return False
    try:
        return len(base64.b64decode(meta, validate=True)) > OVERHEAD
    except (binascii.Error, ValueError):
        return False


def _error(message: str, status: int):
    return jsonify(error=message), status


@bp.get("/api/shares")
@login_required
def mine():
    shares.purge_expired()
    return jsonify(shares=[_public(s) for s in shares.list_for(g.user["_id"])],
                   used=shares.stored_bytes(g.user["_id"]),
                   quota=current_app.config["QUOTA_BYTES"])


@bp.post("/api/shares")
@login_required
def create():
    blob = request.files.get("blob")
    meta = request.form.get("meta", "")
    lifetime = LIFETIMES.get(request.form.get("expires", ""))
    limit_text = request.form.get("max_downloads", "")
    max_downloads = int(limit_text) if limit_text.isdecimal() else 0
    if not blob or not _valid_meta(meta) or not lifetime or max_downloads not in DOWNLOAD_LIMITS:
        return _error("That request was incomplete. Reload the page and try again.", 400)
    if throttled("share", 60, timedelta(hours=1)):
        return _error("Too many links in the last hour. Try again later.", 429)

    limit = current_app.config["MAX_FILE_BYTES"]
    data = blob.read(limit + OVERHEAD + 1)
    if len(data) > limit + OVERHEAD:
        return _error(f"Files can be up to {human_size(limit)}.", 413)
    if len(data) <= OVERHEAD:
        return _error("That file is empty.", 400)
    if shares.stored_bytes(g.user["_id"]) + len(data) > current_app.config["QUOTA_BYTES"]:
        return _error("Not enough space. Cancel an active link to free some.", 409)

    record = shares.create(g.user["_id"], data, meta, request.form.get("passphrase") == "1",
                           max_downloads, lifetime)
    security.log(g.user["_id"], "LINK_CREATED", client_ip())
    return jsonify(id=record["_id"], path=f"/s/{record['_id']}"), 201


@bp.post("/api/shares/<share_id>/revoke")
@login_required
def revoke(share_id):
    if not shares.end(share_id, "revoked", g.user["_id"]):
        abort(404)
    security.log(g.user["_id"], "LINK_CANCELLED", client_ip())
    return jsonify(ok=True)


@bp.post("/api/shares/<share_id>/remove")
@login_required
def remove(share_id):
    if not shares.forget(share_id, g.user["_id"]):
        abort(404)
    return jsonify(ok=True)


# ---- Recipient side: no account needed. The decryption key never reaches these. ----

@bp.get("/s/<share_id>")
def receive(share_id):
    return render_template("receive.html", share_id=share_id)


@bp.get("/api/s/<share_id>")
def status(share_id):
    share = shares.get(share_id)
    if not share:
        return _error("This link does not exist. Check that you copied all of it.", 404)
    if share["status"] != "active" or share["expires_at"] <= datetime.now(UTC):
        return _error(ENDED.get(share["status"], ENDED["expired"]), 410)
    return jsonify(meta=share["meta"], size=share["size"] - OVERHEAD,
                   has_passphrase=share["has_passphrase"],
                   expires_at=share["expires_at"].isoformat(),
                   downloads_left=share["max_downloads"] - share["downloads"])


@bp.post("/api/s/<share_id>/opened")
def opened(share_id):
    if not throttled("opened", 120):
        shares.record_view(share_id)
    return "", 204


@bp.post("/api/s/<share_id>/download")
def download(share_id):
    if throttled("download", 60):
        return _error("Too many downloads from this address. Wait a few minutes.", 429)
    data = shares.claim_download(share_id)
    if data is None:
        return _error("This link is no longer available.", 410)
    return send_file(BytesIO(data), mimetype="application/octet-stream")
