from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from ..database import security, users
from ..services import authentication as auth
from ..services import recovery
from ..services.validation import password_errors

bp = Blueprint("recovery", __name__)


@bp.route("/recover_account", methods=["GET", "POST"])
def recover_account():
    if request.method == "GET":
        return render_template("recover_account.html", sent=False)
    if auth.throttled("recovery", 5):
        flash("Too many requests. Wait 15 minutes, then try again.", "error")
        return render_template("recover_account.html", sent=False), 429
    recovery.request_reset(request.form.get("email", "").strip().lower())
    # Same answer whether or not the account exists.
    return render_template("recover_account.html", sent=True)


@bp.route("/reset_password/<token>", methods=["GET", "POST"])
def reset_password(token):
    if not recovery.token_is_valid(token):
        flash("That reset link has expired or was already used. Request a new one.", "error")
        return redirect(url_for("recovery.recover_account"))
    if request.method == "GET":
        return render_template("reset_password.html", errors=[])

    password = request.form.get("password", "")
    errors = password_errors(password, request.form.get("confirm_password", ""))
    if errors:
        return render_template("reset_password.html", errors=errors), 400
    user = recovery.claim(token)
    if not user:
        flash("That reset link has expired or was already used. Request a new one.", "error")
        return redirect(url_for("recovery.recover_account"))
    users.set_password(user["_id"], auth.hash_password(password))
    security.clear_attempts(f"login:{user['_id']}:{auth.client_ip()}")
    security.log(user["_id"], "PASSWORD_RESET", auth.client_ip())
    session.clear()
    flash("Password changed. Log in with the new one.", "success")
    return redirect(url_for("auth.login"))
