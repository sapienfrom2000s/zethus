from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from zethus import jobs_api, webhook
from zethus.webhook_handler import WebhookHandler


def create_app(handler: WebhookHandler) -> FastAPI:
    # Without openapi_url, there is no public /docs page.
    app = FastAPI(openapi_url=None, exception_handlers={HTTPException: send_error})
    app.state.jobs = handler.jobs
    app.state.connection = handler.connection
    app.state.webhook_token = handler.webhook_token
    app.state.dedup_window = handler.dedup_window
    app.state.data_dir = handler.data_dir
    app.include_router(jobs_api.router)
    app.include_router(webhook.router)
    app.mount("/", handler)
    return app


async def send_error(request: Request, error: HTTPException) -> JSONResponse:
    return JSONResponse({"error": error.detail}, error.status_code)
