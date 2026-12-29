from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncEngine
from starlette.exceptions import HTTPException

from zethus import jobs_api, login, webhook
from zethus.jobs import Jobs
from zethus.login import SESSION_COOKIE
from zethus.users import Users

DEFAULT_DEDUP_MINUTES = 15

# Every other route needs sign in. The webhook has its own token check.
PUBLIC_PATHS = ["/api/login", "/api/logout", "/webhook/alertmanager"]


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    yield
    # The code after `yield` runs when the server stops.
    await app.state.engine.dispose() # close connections


def create_app(
    engine: AsyncEngine,
    webhook_token: str | None = None,
    dedup_window: timedelta = timedelta(minutes=DEFAULT_DEDUP_MINUTES),
    data_dir: Path = Path("data"),
) -> FastAPI:
    app = FastAPI(
        lifespan=lifespan,
        openapi_url=None,  # no public /docs page
        redirect_slashes=False,
        dependencies=[Depends(check_sign_in)],
        exception_handlers={HTTPException: send_error},
    )
    app.state.jobs = Jobs(engine)
    app.state.engine = engine
    app.state.webhook_token = webhook_token
    app.state.dedup_window = dedup_window
    app.state.data_dir = data_dir
    app.include_router(jobs_api.router)
    app.include_router(login.router)
    app.include_router(webhook.router)
    return app


async def check_sign_in(request: Request) -> None:
    if request.url.path in PUBLIC_PATHS:
        return
    users = Users(request.app.state.engine)
    token = request.cookies.get(SESSION_COOKIE, "")
    email = await users.get_session_email(token, datetime.now(UTC))
    if email is None:
        raise HTTPException(401, "sign in first")
    request.state.email = email


async def send_error(request: Request, error: HTTPException) -> JSONResponse:
    return JSONResponse({"error": error.detail}, error.status_code, error.headers)
