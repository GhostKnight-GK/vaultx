from flask import Blueprint, Response, current_app, render_template, url_for

bp = Blueprint("main", __name__)


@bp.get("/")
def index():
    return render_template("index.html")


@bp.get("/robots.txt")
def robots():
    base = current_app.config["APP_BASE_URL"]
    body = ("User-agent: *\nDisallow: /dashboard\nDisallow: /s/\n"
            f"Disallow: /settings\nDisallow: /reset_password/\nSitemap: {base}/sitemap.xml\n")
    return Response(body, mimetype="text/plain")


@bp.get("/sitemap.xml")
def sitemap():
    base = current_app.config["APP_BASE_URL"]
    urls = "".join(f"<url><loc>{base}{url_for(name)}</loc></url>"
                   for name in ("main.index", "auth.signup", "auth.login"))
    body = ('<?xml version="1.0" encoding="UTF-8"?>'
            f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>')
    return Response(body, mimetype="application/xml")
