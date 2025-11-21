import functools

from flask import (
    Blueprint, flash, g, redirect, render_template, request, session, url_for, abort
)
from werkzeug.security import check_password_hash, generate_password_hash

from .db import get_db

bp = Blueprint("auth", __name__, url_prefix="/auth")


@bp.before_app_request
def load_logged_in_user():
    user_id = session.get("user_id")
    if user_id is None:
        g.user = None
        g.role_ids = {}
        return

    db = get_db()
    user = db.execute(
        "SELECT * FROM webuser WHERE id = ?", (user_id,)
    ).fetchone()
    if user is None:
        g.user = None
        g.role_ids = {}
        return

    g.user = user
    g.role_ids = {}

    if user["usertype"] == "a":
        row = db.execute(
            "SELECT id FROM admin WHERE user_id = ?", (user_id,)
        ).fetchone()
        if row:
            g.role_ids["admin_id"] = row["id"]
    elif user["usertype"] == "d":
        row = db.execute(
            "SELECT id FROM doctor WHERE user_id = ?", (user_id,)
        ).fetchone()
        if row:
            g.role_ids["doctor_id"] = row["id"]
    elif user["usertype"] == "p":
        row = db.execute(
            "SELECT id FROM patient WHERE user_id = ?", (user_id,)
        ).fetchone()
        if row:
            g.role_ids["patient_id"] = row["id"]


def login_required(view):
    @functools.wraps(view)
    def wrapped_view(**kwargs):
        if g.get("user") is None:
            return redirect(url_for("auth.login"))
        return view(**kwargs)

    return wrapped_view


def role_required(role_char):
    """Require a specific usertype: 'a', 'd', or 'p'."""
    def decorator(view):
        @functools.wraps(view)
        def wrapped_view(**kwargs):
            if g.get("user") is None or g.user["usertype"] != role_char:
                abort(403)
            return view(**kwargs)
        return wrapped_view
    return decorator


@bp.route("/register", methods=("GET", "POST"))
def register():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]
        full_name = request.form["full_name"].strip()
        usertype = request.form.get("usertype", "p")  # default patient
        db = get_db()
        error = None

        if not username:
            error = "Username is required."
        elif not password:
            error = "Password is required."
        elif usertype not in ("a", "d", "p"):
            error = "Invalid role selected."
        elif db.execute(
            "SELECT id FROM webuser WHERE username = ?", (username,)
        ).fetchone() is not None:
            error = f"User {username} is already registered."

        if error is None:
            # Create webuser
            db.execute(
                "INSERT INTO webuser (username, password, usertype) VALUES (?, ?, ?)",
                (username, generate_password_hash(password), usertype),
            )
            db.commit()
            user_id = db.execute(
                "SELECT id FROM webuser WHERE username = ?", (username,)
            ).fetchone()["id"]

            # Create role-specific row
            if usertype == "a":
                db.execute(
                    "INSERT INTO admin (user_id, full_name) VALUES (?, ?)",
                    (user_id, full_name),
                )
            elif usertype == "d":
                db.execute(
                    "INSERT INTO doctor (user_id, full_name) VALUES (?, ?)",
                    (user_id, full_name),
                )
            else:
                db.execute(
                    "INSERT INTO patient (user_id, full_name) VALUES (?, ?)",
                    (user_id, full_name),
                )
            db.commit()
            flash("Registration successful. Please log in.")
            return redirect(url_for("auth.login"))

        flash(error)

    return render_template("auth/register.html")


@bp.route("/login", methods=("GET", "POST"))
def login():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]
        db = get_db()
        error = None

        user = db.execute(
            "SELECT * FROM webuser WHERE username = ?", (username,)
        ).fetchone()

        if user is None:
            error = "Incorrect username."
        elif "password" not in user.keys():
            error = "User record is missing password column in database."
        elif not check_password_hash(user["password"], password):
            error = "Incorrect password."

        if error is None:
            session.clear()
            session["user_id"] = user["id"]
            session["usertype"] = user["usertype"]
            return redirect(url_for("index"))

        flash(error)

    return render_template("auth/login.html")


@bp.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.")
    return redirect(url_for("auth.login"))
