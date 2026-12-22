from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from ..database import security, users
from ..middleware.auth_required import login_required
from ..services import authentication as auth
from ..services.validation import password_errors

bp = Blueprint("dashboard", __name__)


@bp.get("/dashboard")
@login_required
def home():
    return render_template("dashboard.html")


@bp.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    errors = []
    if request.method == "POST" and request.form.get("action") == "profile":
        full_name = request.form.get("full_name", "").strip()
        if 2 <= len(full_name) <= 80:
            users.update_name(g.user["_id"], full_name)
            flash("Name updated.", "success")
            return redirect(url_for("dashboard.settings"))
        errors = ["Enter your full name (2 to 80 characters)."]
    elif request.method == "POST":
        password = request.form.get("password", "")
        errors = password_errors(password, request.form.get("confirm_password", ""),
                                 g.user["username"])
        if auth.throttled("password-change", 10):
            errors = ["Too many attempts. Wait 15 minutes, then try again."]
        elif not auth.verify_password(request.form.get("current_password", ""),
                                      g.user["password_hash"]):
            errors.insert(0, "Current password is incorrect.")
        if not errors:
            users.set_password(g.user["_id"], auth.hash_password(password))
            security.log(g.user["_id"], "PASSWORD_CHANGED", auth.client_ip())
            auth.start_session(users.get(g.user["_id"]))
            flash("Password changed. Other sessions were signed out.", "success")
            return redirect(url_for("dashboard.settings"))
    page = render_template("settings.html", errors=errors,
                           events=security.recent_events(g.user["_id"]))
    return page, 400 if errors else 200
