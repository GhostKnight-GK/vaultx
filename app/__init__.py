"""VaultX application factory."""

from flask import Flask, flash, jsonify, redirect, render_template, request, url_for
from flask_wtf.csrf import CSRFError, CSRFProtect
from pymongo.errors import PyMongoError
from werkzeug.middleware.proxy_fix import ProxyFix

from config import load_config

from .database import connection
from .middleware.security import add_security_headers
from .routes import register_blueprints
from .services.validation import human_size

csrf = CSRFProtect()


def wants_json() -> bool:
    return request.accept_mimetypes.best == "application/json"


def create_app(overrides: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update(load_config())
    app.config.update(overrides or {})
    if len(app.config["SECRET_KEY"]) < 32:
        raise RuntimeError("Set SECRET_KEY (32+ characters) in .env. See .env.example.")

    if app.config["TRUST_PROXY"]:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    csrf.init_app(app)
    connection.init_app(app)
    app.after_request(add_security_headers)
    register_blueprints(app)

    app.add_template_filter(human_size, "size")
    app.add_template_filter(lambda d: d.strftime("%d %b %Y, %H:%M UTC"), "when")
    app.context_processor(
        lambda: {"max_file_bytes": app.config["MAX_FILE_BYTES"]}
    )

    def error_page(code: int, title: str, message: str):
        if wants_json():
            return jsonify(error=message), code
        return render_template("error.html", code=code, title=title, message=message), code

    @app.errorhandler(404)
    def not_found(_):
        return error_page(404, "Not found", "That page does not exist.")

    @app.errorhandler(405)
    def bad_method(_):
        return error_page(405, "Not allowed", "That address does not accept this kind of request.")

    @app.errorhandler(413)
    def too_large(_):
        limit = human_size(app.config["MAX_FILE_BYTES"])
        return error_page(413, "File too large", f"Files can be up to {limit}.")

    @app.errorhandler(CSRFError)
    def csrf_failed(_):
        message = "Your form expired. Reload the page and try again."
        if wants_json():
            return jsonify(error=message), 400
        flash(message, "error")
        return redirect(url_for("main.index"))

    @app.errorhandler(PyMongoError)
    def database_down(error):
        app.logger.error("Database error: %s", type(error).__name__)
        return error_page(503, "Database unavailable",
                          "VaultX cannot reach MongoDB. Check that the service is running.")

    return app
