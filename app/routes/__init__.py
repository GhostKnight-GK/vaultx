from . import auth, dashboard, main, recovery, shares


def register_blueprints(app):
    for module in (main, auth, recovery, dashboard, shares):
        app.register_blueprint(module.bp)
