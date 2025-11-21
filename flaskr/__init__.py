import os
from flask import Flask, g, render_template, redirect, url_for

from . import db


def create_app(test_config=None):
    """Application factory."""
    app = Flask(__name__, instance_relative_config=True)

    app.config.from_mapping(
        SECRET_KEY="dev",  # replace in production
        DATABASE=os.path.join(app.instance_path, "hms.sqlite"),
    )

    if test_config is not None:
        app.config.from_mapping(test_config)
    else:
        # instance/config.py is optional
        app.config.from_pyfile("config.py", silent=True)

    # Ensure instance folder exists
    try:
        os.makedirs(app.instance_path, exist_ok=True)
    except OSError:
        pass

    # Init DB
    db.init_app(app)

    # Register blueprints
    from . import auth, admin, doctor, patient

    app.register_blueprint(auth.bp)
    app.register_blueprint(admin.bp)
    app.register_blueprint(doctor.bp)
    app.register_blueprint(patient.bp)

    # Index / home
    @app.route("/")
    def index():
        if getattr(g, "user", None) is None:
            return redirect(url_for("auth.login"))
        return render_template("home.html")

    return app
