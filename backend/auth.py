"""
Authentication + account management API (Flask blueprint).

  GET    /api/auth/csrf              issue/return the CSRF token
  GET    /api/auth/me                current user (or null) + CSRF token
  POST   /api/auth/register          {name, email, password}
  POST   /api/auth/login             {email, password, remember}
  POST   /api/auth/logout
  POST   /api/auth/forgot            {email}              (always answers the same way)
  POST   /api/auth/reset             {token, password}

  PATCH  /api/account/profile        {name, bio}
  POST   /api/account/password       {current_password, new_password}
  DELETE /api/account                {password}
  GET    /api/account/watchlist      POST {ticker}      DELETE /api/account/watchlist/<ticker>
  GET    /api/account/predictions    DELETE (clear history)

Security notes: passwords are hashed with werkzeug (scrypt); sessions are signed
HttpOnly cookies; the session is rotated on login/register (anti fixation);
login and reset requests are throttled; CSRF is enforced in app.py.
"""
import os
import re
import secrets
import sqlite3
import time
from functools import wraps

from flask import Blueprint, current_app, g, jsonify, request, session
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

from data_collection import clean_ticker
from db import get_db
from mailer import send_email
from security import limiter

bp = Blueprint("auth", __name__, url_prefix="/api")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
DUMMY_HASH = generate_password_hash("not-a-real-password")  # equalises timing for unknown emails
MAX_FAILS, WINDOW_SECONDS = 5, 15 * 60
RESET_MAX_AGE = 60 * 60
WATCHLIST_LIMIT = 25


def err(message: str, status: int = 400):
    return jsonify({"error": message}), status


# ----------------------------------------------------------------- session helpers
def new_csrf() -> str:
    session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def ensure_csrf() -> str:
    return session.get("csrf") or new_csrf()


def current_user():
    if "user" not in g:
        g.user = None
        uid = session.get("uid")
        if uid:
            g.user = get_db().execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
            session_version = session.get("sv")
            if g.user is None or session_version is None or session_version != g.user["session_version"]:
                # Missing/mismatched versions revoke old sessions after security upgrades
                # and after password changes/resets.
                session.clear()
                g.user = None
    return g.user


def public_user(row) -> dict:
    return {
        "id": row["id"], "name": row["name"], "email": row["email"], "bio": row["bio"],
        "is_admin": bool(row["is_admin"]), "created_at": row["created_at"], "last_login": row["last_login"],
    }


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if current_user() is None:
            return err("Please sign in to continue.", 401)
        return fn(*args, **kwargs)
    return wrapper


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = current_user()
        if user is None:
            return err("Please sign in to continue.", 401)
        if not user["is_admin"]:
            return err("Only the site administrator can do that.", 403)
        return fn(*args, **kwargs)
    return wrapper


def start_session(user_id: int, remember: bool = False) -> str:
    session.clear()  # drop any pre-login session data (prevents fixation)
    row = get_db().execute("SELECT session_version FROM users WHERE id = ?", (user_id,)).fetchone()
    if row is None:
        raise RuntimeError("Cannot create a session for a missing user")
    session["uid"] = user_id
    session["sv"] = row["session_version"]
    session.permanent = bool(remember)
    return new_csrf()


# ----------------------------------------------------------------- validation + throttling
def validate_password(pw: str) -> str | None:
    if len(pw) < 12:
        return "Password must be at least 12 characters."
    if len(pw) > 128:
        return "Password must be at most 128 characters."
    if not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw):
        return "Password must contain at least one letter and one number."
    return None


def _clean_name(value) -> tuple[str | None, str | None]:
    name = re.sub(r"\s+", " ", str(value or "")).strip()
    if not 1 <= len(name) <= 60:
        return None, "Name must be between 1 and 60 characters."
    return name, None


def _too_many(key: str) -> bool:
    db = get_db()
    db.execute("DELETE FROM login_attempts WHERE ts < ?", (time.time() - WINDOW_SECONDS,))
    n = db.execute("SELECT COUNT(*) FROM login_attempts WHERE key = ?", (key,)).fetchone()[0]
    return n >= MAX_FAILS


def _record_attempt(key: str) -> None:
    db = get_db()
    db.execute("INSERT INTO login_attempts (key, ts) VALUES (?, ?)", (key, time.time()))
    db.commit()


def _clear_attempts(key: str) -> None:
    db = get_db()
    db.execute("DELETE FROM login_attempts WHERE key = ?", (key,))
    db.commit()


def _body() -> dict:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


<<<<<<< HEAD
def _start_trial(user_id: int, email: str) -> None:
    from billing import TRIAL_DAYS, email_hash
    db = get_db()
    key = email_hash(email)
    db.execute("INSERT OR IGNORE INTO used_trials (email_hash, trial_ends_at) VALUES (?, ?)",
               (key, time.time() + TRIAL_DAYS * 86400))
    db.execute("UPDATE users SET trial_ends_at = (SELECT trial_ends_at FROM used_trials WHERE email_hash = ?) "
               "WHERE id = ?", (key, user_id))
    db.commit()


=======
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
# ----------------------------------------------------------------- auth endpoints
@bp.get("/auth/csrf")
def csrf():
    return jsonify({"csrf": ensure_csrf()})


@bp.get("/auth/me")
def me():
    user = current_user()
    return jsonify({"user": public_user(user) if user else None, "csrf": ensure_csrf()})


@bp.post("/auth/register")
@limiter.limit("5 per hour")
def register():
    data = _body()
    name, problem = _clean_name(data.get("name"))
    if problem:
        return err(problem)
    email = str(data.get("email", "")).strip().lower()
    if not EMAIL_RE.match(email) or len(email) > 254:
        return err("Please enter a valid email address.")
    password = str(data.get("password", ""))
    problem = validate_password(password)
    if problem:
        return err(problem)

    db = get_db()
    # Public registration must never grant administrator privileges.
    try:
        cur = db.execute(
            "INSERT INTO users (name, email, password_hash, is_admin, last_login) VALUES (?, ?, ?, 0, datetime('now'))",
            (name, email, generate_password_hash(password)),
        )
        db.commit()
    except sqlite3.IntegrityError:
        return err("An account with this email already exists. Try signing in.", 409)

<<<<<<< HEAD
    _start_trial(cur.lastrowid, email)
=======
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
    token = start_session(cur.lastrowid, remember=True)
    user = db.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
    return jsonify({"user": public_user(user), "csrf": token}), 201


@bp.post("/auth/login")
@limiter.limit("10 per 15 minutes")
def login():
    data = _body()
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    key = f"login|{email}|{request.remote_addr}"
    if _too_many(key):
        return err("Too many failed attempts. Please wait 15 minutes and try again.", 429)

    db = get_db()
    row = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    ok = check_password_hash(row["password_hash"] if row else DUMMY_HASH, password) and row is not None
    if not ok:
        _record_attempt(key)
        return err("Invalid email or password.", 401)

    _clear_attempts(key)
    db.execute("UPDATE users SET last_login = datetime('now') WHERE id = ?", (row["id"],))
    db.commit()
    token = start_session(row["id"], remember=bool(data.get("remember")))
    row = db.execute("SELECT * FROM users WHERE id = ?", (row["id"],)).fetchone()
    return jsonify({"user": public_user(row), "csrf": token})


@bp.post("/auth/logout")
def logout():
    session.clear()
    return jsonify({"ok": True, "csrf": new_csrf()})


@bp.post("/auth/forgot")
@limiter.limit("5 per hour")
def forgot():
    generic = jsonify({"message": "If an account exists for that email, a reset link has been sent."})
    key = f"forgot|{request.remote_addr}"
    if _too_many(key):
        return err("Too many requests. Please wait 15 minutes and try again.", 429)
    _record_attempt(key)

    email = str(_body().get("email", "")).strip().lower()
    row = get_db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    if row:
        serializer = URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="password-reset")
        token = serializer.dumps({"uid": row["id"], "h": row["password_hash"][-16:]})  # single use: hash changes
        base = os.environ.get("BASE_URL") or request.host_url.rstrip("/")
        try:
<<<<<<< HEAD
            send_email(row["email"], "Reset your PREDIX-AI password",
=======
            send_email(row["email"], "Reset your Stock Sentiment SVM password",
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
                       f"Hi {row['name']},\n\nUse this link to choose a new password "
                       f"(valid for 1 hour):\n\n{base}/reset?token={token}\n\n"
                       "If you did not request this, you can ignore this email.")
        except Exception as exc:  # never reveal delivery problems to the requester
            current_app.logger.error("reset email failed: %s", exc)
    return generic


@bp.post("/auth/reset")
@limiter.limit("10 per hour")
def reset():
    data = _body()
    password = str(data.get("password", ""))
    problem = validate_password(password)
    if problem:
        return err(problem)
    serializer = URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="password-reset")
    try:
        payload = serializer.loads(str(data.get("token", "")), max_age=RESET_MAX_AGE)
    except SignatureExpired:
        return err("This reset link has expired. Please request a new one.", 400)
    except BadSignature:
        return err("This reset link is invalid.", 400)

    db = get_db()
    row = db.execute("SELECT * FROM users WHERE id = ?", (payload.get("uid"),)).fetchone()
    if row is None or row["password_hash"][-16:] != payload.get("h"):
        return err("This reset link is invalid or has already been used.", 400)
    db.execute("UPDATE users SET password_hash = ?, session_version = session_version + 1 WHERE id = ?", (generate_password_hash(password), row["id"]))
    db.commit()
    return jsonify({"message": "Password updated. You can now sign in."})


# ----------------------------------------------------------------- account endpoints
@bp.patch("/account/profile")
@login_required
def update_profile():
    data = _body()
    name, problem = _clean_name(data.get("name"))
    if problem:
        return err(problem)
    bio = str(data.get("bio", "")).strip()
    if len(bio) > 280:
        return err("Bio must be at most 280 characters.")
    db = get_db()
    db.execute("UPDATE users SET name = ?, bio = ? WHERE id = ?", (name, bio, current_user()["id"]))
    db.commit()
    row = db.execute("SELECT * FROM users WHERE id = ?", (current_user()["id"],)).fetchone()
    return jsonify({"user": public_user(row)})


@bp.post("/account/password")
@login_required
def change_password():
    data = _body()
    user = current_user()
    if not check_password_hash(user["password_hash"], str(data.get("current_password", ""))):
        return err("Your current password is incorrect.")
    new = str(data.get("new_password", ""))
    problem = validate_password(new)
    if problem:
        return err(problem)
    if check_password_hash(user["password_hash"], new):
        return err("Choose a password different from your current one.")
    db = get_db()
    db.execute("UPDATE users SET password_hash = ?, session_version = session_version + 1 WHERE id = ?", (generate_password_hash(new), user["id"]))
    db.commit()
    session.clear()  # revoke this session too; require a fresh login
    return jsonify({"message": "Password changed. Please sign in again."})


@bp.delete("/account")
@login_required
def delete_account():
    user = current_user()
    if not check_password_hash(user["password_hash"], str(_body().get("password", ""))):
        return err("Password is incorrect.")
<<<<<<< HEAD
    from billing import GatewayError, cancel_for_user, email_hash
    try:
        cancel_for_user(user["id"], at_cycle_end=False)  # never leave autopay running
    except GatewayError as exc:
        current_app.logger.error("cancel before delete failed: %s", exc)
        return err("We could not stop your autopay, so the account was not deleted. Please try again.", 502)
    db = get_db()
    db.execute("INSERT OR IGNORE INTO used_trials (email_hash, trial_ends_at) VALUES (?, ?)",
               (email_hash(user["email"]), float(user["trial_ends_at"] or 0)))
=======
    db = get_db()
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
    db.execute("DELETE FROM users WHERE id = ?", (user["id"],))  # cascades to watchlist + predictions
    db.commit()
    session.clear()
    return jsonify({"ok": True, "csrf": new_csrf()})


@bp.get("/account/watchlist")
@login_required
def get_watchlist():
    rows = get_db().execute(
        "SELECT ticker FROM watchlist WHERE user_id = ? ORDER BY added_at, ticker", (current_user()["id"],)
    ).fetchall()
    return jsonify([r["ticker"] for r in rows])


@bp.post("/account/watchlist")
@login_required
def add_watchlist():
    try:
        ticker = clean_ticker(_body().get("ticker", ""))
    except ValueError as exc:
        return err(str(exc))
    db = get_db()
    uid = current_user()["id"]
    if db.execute("SELECT COUNT(*) FROM watchlist WHERE user_id = ?", (uid,)).fetchone()[0] >= WATCHLIST_LIMIT:
        return err(f"Watchlist is limited to {WATCHLIST_LIMIT} tickers.")
    db.execute("INSERT OR IGNORE INTO watchlist (user_id, ticker) VALUES (?, ?)", (uid, ticker))
    db.commit()
    return get_watchlist()


@bp.delete("/account/watchlist/<ticker>")
@login_required
def remove_watchlist(ticker):
    try:
        ticker = clean_ticker(ticker)
    except ValueError as exc:
        return err(str(exc))
    db = get_db()
    db.execute("DELETE FROM watchlist WHERE user_id = ? AND ticker = ?", (current_user()["id"], ticker))
    db.commit()
    return get_watchlist()


@bp.get("/account/predictions")
@login_required
def get_predictions():
    limit = max(1, min(int(request.args.get("limit", 25) or 25), 100))
    rows = get_db().execute(
        "SELECT ticker, as_of, direction, prob_up, last_close, predicted_close, created_at "
        "FROM predictions WHERE user_id = ? ORDER BY id DESC LIMIT ?", (current_user()["id"], limit)
    ).fetchall()
    return jsonify([dict(r) for r in rows])


@bp.delete("/account/predictions")
@login_required
def clear_predictions():
    db = get_db()
    db.execute("DELETE FROM predictions WHERE user_id = ?", (current_user()["id"],))
    db.commit()
    return jsonify({"ok": True})


def record_prediction(user_id: int, result: dict) -> None:
    """Called by the predict endpoint to keep a per-user history."""
    db = get_db()
    db.execute(
        "INSERT INTO predictions (user_id, ticker, as_of, direction, prob_up, last_close, predicted_close) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (user_id, result["ticker"], result["as_of"], result["direction"], result["prob_up"],
         result["last_close"], result["predicted_next_close"]),
    )
    db.commit()
