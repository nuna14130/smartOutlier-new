
import hashlib
import hmac
import os
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path


DB_PATH = Path(
    os.environ.get("SMARTOUTLIER_DB_PATH", "smartoutlier.db")
)

SESSION_DAYS = 7


def connect():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=10000")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE COLLATE NOCASE,
            salt BLOB NOT NULL,
            password_hash BLOB NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS login_sessions (
            token_hash TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            expires_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    conn.commit()
    return conn


def hash_password(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        600_000
    )


def create_user(username, password):
    username = username.strip()

    if not 3 <= len(username) <= 50:
        return False, "اسم المستخدم يجب أن يكون من 3 إلى 50 حرفًا."

    if len(password) < 8:
        return False, "كلمة المرور قصيرة جدًا."

    salt = os.urandom(16)
    hashed = hash_password(password, salt)

    try:
        with connect() as conn:
            conn.execute(
                """
                INSERT INTO users (
                    username,
                    salt,
                    password_hash
                )
                VALUES (?, ?, ?)
                """,
                (username, salt, hashed)
            )
    except sqlite3.IntegrityError:
        return False, "اسم المستخدم موجود بالفعل."

    return True, "تم إنشاء الحساب."


def authenticate_user(username, password):
    with connect() as conn:
        user = conn.execute(
            "SELECT * FROM users WHERE username = ?",
            (username.strip(),)
        ).fetchone()

    if user and hmac.compare_digest(
        user["password_hash"],
        hash_password(password, user["salt"])
    ):
        return {
            "id": user["id"],
            "username": user["username"]
        }

    return None


def _hash_token(token):
    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


def create_login_session(user_id):
    token = secrets.token_urlsafe(32)

    expires_at = (
        datetime.now(timezone.utc)
        + timedelta(days=SESSION_DAYS)
    ).isoformat()

    with connect() as conn:
        conn.execute(
            """
            INSERT INTO login_sessions (
                token_hash,
                user_id,
                expires_at
            )
            VALUES (?, ?, ?)
            """,
            (
                _hash_token(token),
                int(user_id),
                expires_at
            )
        )

    return token


def get_session_user(token):
    if not token or not isinstance(token, str):
        return None

    now = datetime.now(timezone.utc)

    with connect() as conn:
        row = conn.execute(
            """
            SELECT
                users.id,
                users.username,
                login_sessions.expires_at
            FROM login_sessions
            JOIN users
                ON users.id = login_sessions.user_id
            WHERE login_sessions.token_hash = ?
            """,
            (_hash_token(token),)
        ).fetchone()

    if row is None:
        return None

    try:
        expires_at = datetime.fromisoformat(
            row["expires_at"]
        )
    except ValueError:
        return None

    if expires_at <= now:
        revoke_login_session(token)
        return None

    return {
        "id": row["id"],
        "username": row["username"]
    }


def revoke_login_session(token):
    if not token:
        return

    with connect() as conn:
        conn.execute(
            """
            DELETE FROM login_sessions
            WHERE token_hash = ?
            """,
            (_hash_token(token),)
        )
