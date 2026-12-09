import secrets
import sqlite3
from functools import wraps

from flask import (Blueprint, abort, flash, g, jsonify, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

import queries as q
from db import get_db

bp = Blueprint("auth", __name__)


@bp.before_app_request
def load_user():
    pid = session.get("player_id")
    g.user = q.get_player(get_db(), pid) if pid else None
    if pid and g.user is None:
        session.clear()


def _is_api():
    return request.path.startswith("/api/")


def csrf_token():
    # One random token per session; every HTML form posts it back.
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)
    return session["csrf_token"]


@bp.app_context_processor
def inject_csrf():
    return {"csrf_token": csrf_token}


@bp.before_app_request
def check_csrf():
    # HTML form posts must carry the session's token. The JSON API under /api/ is exempt.
    if request.method == "POST" and not _is_api():
        sent = request.form.get("csrf_token", "")
        if not sent or not secrets.compare_digest(sent, session.get("csrf_token", "")):
            abort(400, "Your form expired or was not sent from this site. Please try again.")


def login_required(view):
    @wraps(view)
    def wrapped(*a, **kw):
        if g.user is None:
            if _is_api():
                return jsonify(error="login required"), 401
            return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
        return view(*a, **kw)
    return wrapped


@bp.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        full_name = request.form.get("full_name", "").strip()
        password = request.form.get("password", "")
        if not (username and full_name and len(password) >= 6):
            flash("All fields required; password at least 6 characters.")
        else:
            db = get_db()
            try:
                with db:
                    pid = q.create_player(db, username, generate_password_hash(password), full_name)
            except sqlite3.IntegrityError:
                flash("That username is taken.")
            else:
                session.clear()
                session["player_id"] = pid
                return redirect(url_for("web.tournaments"))
    return render_template("signup.html")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = q.get_player_by_username(get_db(), request.form.get("username", "").strip())
        if user and check_password_hash(user["password_hash"], request.form.get("password", "")):
            session.clear()
            session["player_id"] = user["player_id"]
            nxt = request.args.get("next", "")
            return redirect(nxt if nxt.startswith("/") and not nxt.startswith("//") else url_for("web.tournaments"))
        flash("Invalid username or password.")
    return render_template("login.html")


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("auth.login"))


@bp.route("/api/login", methods=["POST"])
def api_login():
    data = request.get_json(silent=True) or {}
    user = q.get_player_by_username(get_db(), str(data.get("username", "")))
    if user and check_password_hash(user["password_hash"], str(data.get("password", ""))):
        session.clear()
        session["player_id"] = user["player_id"]
        return jsonify(player_id=user["player_id"], role=user["role"])
    return jsonify(error="invalid credentials"), 401
