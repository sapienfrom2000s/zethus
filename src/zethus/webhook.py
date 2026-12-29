import json
import secrets

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse

from zethus.alertmanager.alerts import InvalidPayload
from zethus.alertmanager.handler import handler as alertmanager_handler
from zethus.run_jobs import start_pending_jobs


async def check_token(request: Request) -> None:
    token = request.app.state.webhook_token
    if token is None:
        return
    sent = request.headers.get("authorization", "").encode("latin-1")
    if not secrets.compare_digest(sent, f"Bearer {token}".encode()):
        raise HTTPException(401, "unauthorized")


router = APIRouter()


@router.post("/webhook/alertmanager", dependencies=[Depends(check_token)])
async def receive_alerts(request: Request) -> JSONResponse:
    state = request.app.state
    try:
        payload = json.loads(await request.body())
    except ValueError as error:
        raise HTTPException(400, "body is not valid JSON") from error
    try:
        status, response = await alertmanager_handler(
            payload, state.jobs, state.dedup_window
        )
    except InvalidPayload as error:
        raise HTTPException(400, str(error)) from error
    await start_pending_jobs(state.jobs, state.engine, state.data_dir)
    return JSONResponse(response, status)
