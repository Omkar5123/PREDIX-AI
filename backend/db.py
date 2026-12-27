"""SQLite helpers (standard library only). One connection per request."""
import sqlite3

from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT    NOT NULL,
    email         TEXT    NOT NULL UNIQUE,
    password_hash TEXT    NOT NULL,
    bio           TEXT    NOT NULL DEFAULT '',
    is_admin      INTEGER NOT NULL DEFAULT 0,
    created_at    TEXT    NOT NULL DEFAULT (datetime('now')),
    last_login    TEXT,
    session_version INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS watchlist (
    user_id  INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    ticker   TEXT    NOT NULL,
    added_at TEXT    NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (user_id, ticker)
);
CREATE TABLE IF NOT EXISTS predictions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    ticker          TEXT    NOT NULL,
    as_of           TEXT,
    direction       TEXT,
    prob_up         REAL,
    last_close      REAL,
    predicted_close REAL,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_predictions_user ON predictions (user_id, id DESC);
CREATE TABLE IF NOT EXISTS login_attempts (
    key TEXT NOT NULL,
    ts  REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_login_attempts ON login_attempts (key, ts);
<<<<<<< HEAD
CREATE TABLE IF NOT EXISTS subscriptions (
    user_id          INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    subscription_id  TEXT    NOT NULL UNIQUE,
    status           TEXT    NOT NULL,
    paid_until       REAL    NOT NULL DEFAULT 0,
    cancel_requested INTEGER NOT NULL DEFAULT 0,
    synced_at        REAL    NOT NULL DEFAULT 0
);
-- one free trial per email, even after account deletion (stores only a hash)
CREATE TABLE IF NOT EXISTS used_trials (
    email_hash    TEXT PRIMARY KEY,
    trial_ends_at REAL NOT NULL
);
=======
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
"""


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(app):
    with sqlite3.connect(app.config["DATABASE"]) as con:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA foreign_keys=ON")
        con.executescript(SCHEMA)
        # Backward-compatible migration for existing production databases.
        columns = {row[1] for row in con.execute("PRAGMA table_info(users)")}
        if "session_version" not in columns:
            con.execute("ALTER TABLE users ADD COLUMN session_version INTEGER NOT NULL DEFAULT 0")
<<<<<<< HEAD
        if "trial_ends_at" not in columns:
            con.execute("ALTER TABLE users ADD COLUMN trial_ends_at REAL")
        # Accounts that existed before subscriptions launched get 7 days from now.
        con.execute("UPDATE users SET trial_ends_at = CAST(strftime('%s','now') AS REAL) + 7 * 86400 "
                    "WHERE trial_ends_at IS NULL")
=======
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
    app.teardown_appcontext(close_db)
