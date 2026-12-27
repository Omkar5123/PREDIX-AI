"""Create or promote an administrator account from a trusted terminal.

Run from the repository root:
    python backend/create_admin.py
This script never exposes an admin-registration route to the public internet.
"""
import getpass
import os
import re
import sqlite3
from pathlib import Path

from werkzeug.security import generate_password_hash

ROOT = Path(__file__).resolve().parent.parent
INSTANCE_DIR = Path(os.environ.get("INSTANCE_DIR", ROOT / "instance"))
DATABASE = Path(os.environ.get("DATABASE_PATH", INSTANCE_DIR / "app.db"))


def main():
    if not DATABASE.exists():
        raise SystemExit(
            f"Database not found at {DATABASE}. Deploy/start the app once or set DATABASE_PATH correctly."
        )
    email = input("Administrator email: ").strip().lower()
    if len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise SystemExit("Enter a valid email address.")
    password = getpass.getpass("New administrator password (12+ characters): ")
    if len(password) < 12 or len(password) > 128:
        raise SystemExit("Password must be between 12 and 128 characters.")
    confirm = getpass.getpass("Confirm password: ")
    if password != confirm:
        raise SystemExit("Passwords do not match.")

    with sqlite3.connect(DATABASE) as db:
        db.row_factory = sqlite3.Row
        row = db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if row:
            db.execute(
                "UPDATE users SET is_admin = 1, password_hash = ?, "
                "session_version = session_version + 1 WHERE id = ?",
                (generate_password_hash(password), row["id"]),
            )
            action = "promoted and password reset"
        else:
            name = input("Administrator display name: ").strip()[:60]
            if not name:
                raise SystemExit("Name cannot be empty.")
            db.execute(
                "INSERT INTO users (name, email, password_hash, is_admin) VALUES (?, ?, ?, 1)",
                (name, email, generate_password_hash(password)),
            )
            action = "created"
    print(f"Administrator account {action}: {email}")
    print("Remove any temporary terminal access and store the password in a password manager.")


if __name__ == "__main__":
    main()
