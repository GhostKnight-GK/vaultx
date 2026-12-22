import time
from functools import wraps

from flask import flash, g, jsonify, redirect, request, session, url_for

from ..services.authentication import current_user


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        g.user = current_user()
        if g.user is None:
            if request.path.startswith("/api/"):
                return jsonify(error="Your session ended. Log in again."), 401
            flash("Log in to open your vault.", "info")
            return redirect(url_for("auth.login"))
        if request.endpoint != "shares.mine":  # background polling is not activity
            session["seen"] = int(time.time())
        return view(*args, **kwargs)

    return wrapped
