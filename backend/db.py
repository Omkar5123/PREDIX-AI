"""Database helpers. One connection per request.

User data lives in MySQL when MYSQL_URL is set, otherwise in a local SQLite file.
Queries are written once in SQLite style; the MySQL connection translates them.
"""
import sqlite3
from pathlib import Path
from urllib.parse import unquote, urlparse

import pymysql
from flask import current_app, g

IntegrityError = (sqlite3.IntegrityError, pymysql.IntegrityError)
# Parents first, so foreign keys are satisfied while importing.
TABLES = ("users", "watchlist", "predictions", "login_attempts", "subscriptions", "used_trials")
_NOW = "DATE_FORMAT(UTC_TIMESTAMP(), '%Y-%m-%d %H:%i:%s')"  # same text as SQLite datetime('now')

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
"""


def _mysql_schema() -> list[str]:
    now = f"({_NOW})"
    user_fk = "FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE"
    return [
        f"""CREATE TABLE IF NOT EXISTS users (
            id BIGINT PRIMARY KEY AUTO_INCREMENT, name VARCHAR(60) NOT NULL,
            email VARCHAR(254) NOT NULL UNIQUE, password_hash VARCHAR(255) NOT NULL,
            bio VARCHAR(280) NOT NULL DEFAULT '', is_admin TINYINT NOT NULL DEFAULT 0,
            created_at VARCHAR(19) NOT NULL DEFAULT {now}, last_login VARCHAR(19),
            session_version INT NOT NULL DEFAULT 0, trial_ends_at DOUBLE)""",
        f"""CREATE TABLE IF NOT EXISTS watchlist (
            user_id BIGINT NOT NULL, ticker VARCHAR(32) NOT NULL,
            added_at VARCHAR(19) NOT NULL DEFAULT {now},
            PRIMARY KEY (user_id, ticker), {user_fk})""",
        f"""CREATE TABLE IF NOT EXISTS predictions (
            id BIGINT PRIMARY KEY AUTO_INCREMENT, user_id BIGINT NOT NULL,
            ticker VARCHAR(32) NOT NULL, as_of VARCHAR(32), direction VARCHAR(8),
            prob_up DOUBLE, last_close DOUBLE, predicted_close DOUBLE,
            created_at VARCHAR(19) NOT NULL DEFAULT {now},
            INDEX idx_predictions_user (user_id, id), {user_fk})""",
        """CREATE TABLE IF NOT EXISTS login_attempts (
            `key` VARCHAR(320) NOT NULL, ts DOUBLE NOT NULL,
            INDEX idx_login_attempts (`key`, ts))""",
        f"""CREATE TABLE IF NOT EXISTS subscriptions (
            user_id BIGINT PRIMARY KEY, subscription_id VARCHAR(64) NOT NULL UNIQUE,
            status VARCHAR(32) NOT NULL, paid_until DOUBLE NOT NULL DEFAULT 0,
            cancel_requested TINYINT NOT NULL DEFAULT 0, synced_at DOUBLE NOT NULL DEFAULT 0, {user_fk})""",
        """CREATE TABLE IF NOT EXISTS used_trials (
            email_hash CHAR(64) PRIMARY KEY, trial_ends_at DOUBLE NOT NULL)""",
        "CREATE TABLE IF NOT EXISTS migrations (name VARCHAR(64) PRIMARY KEY)",
    ]


class Row(dict):
    """Like sqlite3.Row: read a column by name or by position."""

    def __getitem__(self, key):
        return list(self.values())[key] if isinstance(key, int) else super().__getitem__(key)


class _RowCursor(pymysql.cursors.DictCursor):
    dict_type = Row


class MySQLConnection:
    """The part of the sqlite3.Connection interface this app uses."""

    def __init__(self, url: str):
        u = urlparse(url)
        # autocommit: no transaction (or its locks) stays open between statements.
        self.raw = pymysql.connect(
            host=u.hostname, port=u.port or 3306, user=unquote(u.username or ""),
            password=unquote(u.password or ""), database=u.path.lstrip("/"),
            charset="utf8mb4", autocommit=True, connect_timeout=10, cursorclass=_RowCursor,
        )

    @staticmethod
    def translate(sql: str) -> str:
        sql = sql.replace("%", "%%").replace("?", "%s")
        sql = sql.replace("datetime('now')", _NOW.replace("%", "%%"))
        sql = sql.replace("INSERT OR IGNORE", "INSERT IGNORE")
        return sql.replace("ON CONFLICT(user_id) DO UPDATE SET", "AS excluded ON DUPLICATE KEY UPDATE")

    def execute(self, sql: str, params=()):
        cur = self.raw.cursor()
        cur.execute(self.translate(sql), tuple(params))
        return cur

    def commit(self):
        self.raw.commit()

    def close(self):
        self.raw.close()


def connect(mysql_url: str | None, sqlite_path: str):
    if mysql_url:
        return MySQLConnection(mysql_url)
    con = sqlite3.connect(sqlite_path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def get_db():
    if "db" not in g:
        g.db = connect(current_app.config["MYSQL_URL"], current_app.config["DATABASE"])
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def import_sqlite(db: MySQLConnection, sqlite_path: str) -> None:
    """Copy the old SQLite accounts into MySQL, once. The SQLite file is only read."""
    if not Path(sqlite_path).is_file():
        return
    if db.execute("SELECT 1 FROM migrations WHERE name = 'sqlite_import'").fetchone():
        return
    if db.execute("SELECT 1 FROM users LIMIT 1").fetchone():
        return  # never merge old ids into accounts that already exist
    old = sqlite3.connect(sqlite_path)
    old.row_factory = sqlite3.Row
    try:
        present = {r[0] for r in old.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        db.raw.begin()
        try:
            for table in TABLES:
                if table not in present:
                    continue
                for row in old.execute(f"SELECT * FROM {table}"):
                    cols = ", ".join(f"`{c}`" for c in row.keys())
                    marks = ", ".join("?" for _ in row.keys())
                    db.execute(f"INSERT INTO {table} ({cols}) VALUES ({marks})", tuple(row))
            db.execute("INSERT INTO migrations (name) VALUES ('sqlite_import')")
            db.commit()
        except Exception:
            db.raw.rollback()
            raise
        # Never reuse the id of a deleted account: an old session cookie could match it.
        if "sqlite_sequence" in present:
            for name, seq in old.execute("SELECT name, seq FROM sqlite_sequence").fetchall():
                if name in ("users", "predictions"):
                    db.execute(f"ALTER TABLE {name} AUTO_INCREMENT = {int(seq) + 1}")
    finally:
        old.close()


def _init_mysql(app):
    db = MySQLConnection(app.config["MYSQL_URL"])
    try:
        for statement in _mysql_schema():
            db.raw.cursor().execute(statement)
        import_sqlite(db, app.config["DATABASE"])
        db.execute("UPDATE users SET trial_ends_at = UNIX_TIMESTAMP() + 7 * 86400 WHERE trial_ends_at IS NULL")
    finally:
        db.close()


def init_db(app):
    app.teardown_appcontext(close_db)
    if app.config["MYSQL_URL"]:
        _init_mysql(app)
        return
    with sqlite3.connect(app.config["DATABASE"]) as con:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA foreign_keys=ON")
        con.executescript(SCHEMA)
        # Backward-compatible migration for existing production databases.
        columns = {row[1] for row in con.execute("PRAGMA table_info(users)")}
        if "session_version" not in columns:
            con.execute("ALTER TABLE users ADD COLUMN session_version INTEGER NOT NULL DEFAULT 0")
        if "trial_ends_at" not in columns:
            con.execute("ALTER TABLE users ADD COLUMN trial_ends_at REAL")
        # Accounts that existed before subscriptions launched get 7 days from now.
        con.execute("UPDATE users SET trial_ends_at = CAST(strftime('%s','now') AS REAL) + 7 * 86400 "
                    "WHERE trial_ends_at IS NULL")
