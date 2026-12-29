import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from fastapi import APIRouter, FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from zethus.server import create_app
from zethus.users import SESSION_TIME, Users, hash_password

EMAIL = "asha@example.com"
PASSWORD = "a long password"


@pytest.fixture
def app(engine: AsyncEngine) -> FastAPI:
    asyncio.run(Users(engine).add(EMAIL, hash_password(PASSWORD)))
    return create_app(engine)


def request(
    app: FastAPI, route: str, body: object = None, cookie: str = ""
) -> tuple[int, dict[str, Any], str]:
    """Return the status, the body and the cookie that the server sets."""
    return asyncio.run(request_async(app, route, body, cookie))


async def request_async(
    app: FastAPI, route: str, body: object, cookie: str
) -> tuple[int, dict[str, Any], str]:
    method, path = route.split(" ")
    transport = httpx.ASGITransport(app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.request(method, path, json=body, headers={"cookie": cookie})
    return response.status_code, response.json(), response.headers.get("set-cookie", "")


def sign_in(app: FastAPI, email: str = EMAIL, password: str = PASSWORD) -> tuple[int, str]:
    status, _, cookie = request(app, "POST /api/login", {"email": email, "password": password})
    return status, cookie


@pytest.mark.parametrize("path", ["/api/me", "/api/jobs", "/api/jobs/1"])
@pytest.mark.parametrize("cookie", ["", "zethus_session=wrong", "zethus_session="])
def test_without_sign_in_nothing_can_be_read(app: FastAPI, path: str, cookie: str) -> None:
    assert request(app, f"GET {path}", cookie=cookie)[0] == 401


def test_new_route_needs_sign_in_by_default(app: FastAPI) -> None:
    router = APIRouter()

    @router.get("/api/new")
    async def new_route() -> dict[str, str]:
        return {}

    app.include_router(router)

    assert request(app, "GET /api/new")[0] == 401
    cookie = sign_in(app)[1].split(";")[0]
    assert request(app, "GET /api/new", cookie=cookie)[0] == 200


def test_after_sign_in_the_jobs_can_be_read(app: FastAPI) -> None:
    status, cookie = sign_in(app, email=" Asha@Example.com ")

    assert status == 200
    assert "HttpOnly" in cookie and "SameSite=strict" in cookie
    token = "theme=dark; " + cookie.split(";")[0]
    assert request(app, "GET /api/me", cookie=token)[1] == {"email": EMAIL}
    assert request(app, "GET /api/jobs", cookie=token)[0] == 200


@pytest.mark.parametrize(
    ("email", "password"), [(EMAIL, "wrong"), ("other@example.com", PASSWORD), (EMAIL, "")]
)
def test_wrong_email_or_password(app: FastAPI, email: str, password: str) -> None:
    assert sign_in(app, email, password) == (401, "")


@pytest.mark.parametrize("body", [None, [], {}, {"email": EMAIL}, {"email": EMAIL, "password": 1}])
def test_login_without_the_needed_fields_is_422(app: FastAPI, body: object) -> None:
    assert request(app, "POST /api/login", body)[0] == 422


def test_old_cookie_does_not_work_after_sign_out(app: FastAPI) -> None:
    token = sign_in(app)[1].split(";")[0]

    status, _, cookie = request(app, "POST /api/logout", cookie=token)

    assert status == 200
    assert "Max-Age=0" in cookie
    assert request(app, "GET /api/jobs", cookie=token)[0] == 401


def test_session_ends_after_seven_days(app: FastAPI) -> None:
    users = Users(app.state.engine)
    now = datetime(2026, 12, 3, tzinfo=UTC)
    token = asyncio.run(users.start_session(EMAIL, now))

    just_before = now + SESSION_TIME - timedelta(seconds=1)
    assert asyncio.run(users.get_session_email(token, just_before)) == EMAIL
    assert asyncio.run(users.get_session_email(token, now + SESSION_TIME)) is None


async def dump_users_and_sessions(engine: AsyncEngine) -> str:
    async with engine.begin() as conn:
        users = await conn.execute(text("SELECT * FROM users"))
        sessions = await conn.execute(text("SELECT * FROM sessions"))
        return f"{users.all()} {sessions.all()}"


def test_database_has_no_password_and_no_token(app: FastAPI) -> None:
    token = sign_in(app)[1].split(";")[0].split("=")[1]

    dump = asyncio.run(dump_users_and_sessions(app.state.engine))

    assert EMAIL in dump
    assert PASSWORD not in dump
    assert token not in dump


def test_same_email_cannot_be_added_twice(app: FastAPI) -> None:
    assert not asyncio.run(Users(app.state.engine).add(EMAIL.upper(), "hash"))
