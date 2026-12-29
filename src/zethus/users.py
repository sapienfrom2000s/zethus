import hashlib
import secrets
from datetime import datetime, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

SESSION_TIME = timedelta(days=7)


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
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def add(self, email: str, password_hash: str) -> bool:
        """Return False when there is already a user with this email."""
        async with self._engine.begin() as conn:
            result = await conn.execute(
                text(
                    "INSERT INTO users (email, password_hash) VALUES (:email, :password_hash)"
                    " ON CONFLICT DO NOTHING RETURNING id"
                ),
                {"email": clean_email(email), "password_hash": password_hash},
            )
            return result.first() is not None

    async def get_password_hash(self, email: str) -> str:
        async with self._engine.begin() as conn:
            result = await conn.execute(
                text("SELECT password_hash FROM users WHERE email = :email"),
                {"email": clean_email(email)},
            )
            row = result.first()
        return str(row.password_hash) if row else NO_USER_HASH

    async def start_session(self, email: str, now: datetime) -> str:
        """Return the token that the browser sends back in a cookie."""
        token = secrets.token_urlsafe(32)
        async with self._engine.begin() as conn:
            await conn.execute(
                text("DELETE FROM sessions WHERE expires_at <= :now"), {"now": now.isoformat()}
            )
            await conn.execute(
                text(
                    "INSERT INTO sessions (token_hash, user_id, expires_at)"
                    " SELECT :token_hash, id, :expires_at FROM users WHERE email = :email"
                ),
                {
                    "token_hash": _token_hash(token),
                    "expires_at": (now + SESSION_TIME).isoformat(),
                    "email": clean_email(email),
                },
            )
        return token

    async def get_session_email(self, token: str, now: datetime) -> str | None:
        async with self._engine.begin() as conn:
            result = await conn.execute(
                text(
                    "SELECT users.email FROM sessions JOIN users ON users.id = sessions.user_id"
                    " WHERE sessions.token_hash = :token_hash AND sessions.expires_at > :now"
                ),
                {"token_hash": _token_hash(token), "now": now.isoformat()},
            )
            row = result.first()
        return str(row.email) if row else None

    async def end_session(self, token: str) -> None:
        async with self._engine.begin() as conn:
            await conn.execute(
                text("DELETE FROM sessions WHERE token_hash = :token_hash"),
                {"token_hash": _token_hash(token)},
            )
