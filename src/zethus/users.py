import hashlib
import secrets
import sqlite3
from datetime import datetime, timedelta

SESSION_TIME = timedelta(days=7)

USERS_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users (id),
    expires_at TEXT NOT NULL
);
"""


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return salt.hex() + ":" + _scrypt(password, salt).hex()


def password_matches(password: str, password_hash: str) -> bool:
    salt, expected = password_hash.split(":")
    return secrets.compare_digest(_scrypt(password, bytes.fromhex(salt)).hex(), expected)


# scrypt is slow on purpose, so that a stolen database does not give the passwords quickly.
def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=5)


# Checked when the email is not known, so that both cases take the same time.
NO_USER_HASH = hash_password(secrets.token_hex())


def clean_email(email: str) -> str:
    return email.strip().lower()


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class Users:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._conn = connection

    def add(self, email: str, password_hash: str) -> bool:
        """Return False when there is already a user with this email."""
        try:
            self._conn.execute(
                "INSERT INTO users (email, password_hash) VALUES (?, ?)",
                (clean_email(email), password_hash),
            )
        except sqlite3.IntegrityError:
            return False
        self._conn.commit()
        return True

    def get_password_hash(self, email: str) -> str:
        row = self._conn.execute(
            "SELECT password_hash FROM users WHERE email = ?", (clean_email(email),)
        ).fetchone()
        return str(row[0]) if row else NO_USER_HASH

    def start_session(self, email: str, now: datetime) -> str:
        """Return the token that the browser sends back in a cookie."""
        token = secrets.token_urlsafe(32)
        self._conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (now.isoformat(),))
        self._conn.execute(
            "INSERT INTO sessions (token_hash, user_id, expires_at)"
            " SELECT ?, id, ? FROM users WHERE email = ?",
            (_token_hash(token), (now + SESSION_TIME).isoformat(), clean_email(email)),
        )
        self._conn.commit()
        return token

    def get_session_email(self, token: str, now: datetime) -> str | None:
        row = self._conn.execute(
            "SELECT users.email FROM sessions JOIN users ON users.id = sessions.user_id"
            " WHERE sessions.token_hash = ? AND sessions.expires_at > ?",
            (_token_hash(token), now.isoformat()),
        ).fetchone()
        return str(row[0]) if row else None

    def end_session(self, token: str) -> None:
        self._conn.execute("DELETE FROM sessions WHERE token_hash = ?", (_token_hash(token),))
        self._conn.commit()
