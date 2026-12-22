from datetime import timedelta

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from pymongo.errors import DuplicateKeyError

from ..database import security, users
from ..middleware.auth_required import login_required
from ..services import authentication as auth
from ..services.recovery import send_mail
from ..services.validation import registration_errors

bp = Blueprint("auth", __name__)


@bp.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "GET":
        if auth.current_user():
            return redirect(url_for("dashboard.home"))
        return render_template("signup.html", values={}, errors=[])

    values = {key: request.form.get(key, "").strip() for key in ("full_name", "email", "username")}
    values["email"], values["username"] = values["email"].lower(), values["username"].lower()
    password = request.form.get("password", "")
    errors = registration_errors(**values, password=password,
                                 confirm=request.form.get("confirm_password", ""))
    status = 400
    if not errors and auth.throttled("signup", 10, timedelta(hours=1)):
        errors, status = ["Too many sign-ups from this address. Try again in an hour."], 429
    if not errors:
        try:
            user_id = users.create(**values, password_hash=auth.hash_password(password))
        except DuplicateKeyError as error:
            taken = "email" if "email" in (error.details or {}).get("keyPattern", {}) else "username"
            errors = [f"That {taken} is already registered."]
        else:
            security.log(user_id, "ACCOUNT_CREATED", auth.client_ip())
            flash("Account created. Log in to open your vault.", "success")
            return redirect(url_for("auth.login"))
    return render_template("signup.html", values=values, errors=errors), status


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        if auth.current_user():
            return redirect(url_for("dashboard.home"))
        return render_template("login.html", identifier="", errors=[])

    identifier = request.form.get("identifier", "").strip().lower()
    user, reason = auth.attempt_login(identifier, request.form.get("password", ""))
    if reason is None:
        auth.start_session(user)
        security.log(user["_id"], "LOGIN_SUCCESS", auth.client_ip())
        return redirect(url_for("dashboard.home"))

    if reason == "locked":
        if user:  # the attempt that triggered the lock: tell the owner once
            send_mail(user["email"], "VaultX sign-in temporarily locked",
                      "Several wrong passwords were entered for your account. Sign-in from that "
                      "address is locked for 15 minutes. Your files are unaffected.")
        errors, status = ["Too many attempts. Wait 15 minutes, then try again."], 429
    else:
        errors, status = ["Email, username or password is incorrect."], 401
    return render_template("login.html", identifier=identifier, errors=errors), status


@bp.post("/logout")
@login_required
def logout():
    security.log(g.user["_id"], "LOGOUT", auth.client_ip())
    users.end_sessions(g.user["_id"])
    session.clear()
    flash("You are logged out.", "success")
    return redirect(url_for("auth.login"))
