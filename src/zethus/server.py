import sqlite3
from datetime import timedelta
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from zethus import jobs_api, webhook
from zethus.db import Jobs

DEFAULT_DEDUP_MINUTES = 15


def create_app(
    connection: sqlite3.Connection,
    webhook_token: str | None = None,
    dedup_window: timedelta = timedelta(minutes=DEFAULT_DEDUP_MINUTES),
    data_dir: Path = Path("data"),
) -> FastAPI:
    app = FastAPI(
        openapi_url=None,  # no public /docs page
        redirect_slashes=False,
        exception_handlers={HTTPException: send_error},
    )
    app.state.jobs = Jobs(connection)
    app.state.connection = connection
    app.state.webhook_token = webhook_token
    app.state.dedup_window = dedup_window
    app.state.data_dir = data_dir
    app.include_router(jobs_api.router)
    app.include_router(webhook.router)
    return app


async def send_error(request: Request, error: HTTPException) -> JSONResponse:
    return JSONResponse({"error": error.detail}, error.status_code, error.headers)
