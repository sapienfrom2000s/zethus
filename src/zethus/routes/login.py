import asyncio
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from zethus.users import SESSION_TIME, Users, password_matches

SESSION_COOKIE = "zethus_session"


class LoginForm(BaseModel):
    email: str
    password: str


router = APIRouter()


@router.post("/api/login")
async def login(form: LoginForm, request: Request, response: Response) -> dict[str, str]:
    users = Users(request.app.state.engine)
    password_hash = await users.get_password_hash(form.email)
    # The check is slow, so it runs in a thread and does not stop the other requests.
    if not await asyncio.to_thread(password_matches, form.password, password_hash):
        raise HTTPException(401, "wrong email or password")
    response.set_cookie(
        SESSION_COOKIE,
        await users.start_session(form.email, datetime.now(UTC)),
        max_age=int(SESSION_TIME.total_seconds()),
        secure=request.url.scheme == "https",
        httponly=True,  # scripts in the page cannot read it
        samesite="strict",  # other sites cannot use it
    )
    return {}


@router.post("/api/logout")
async def logout(request: Request, response: Response) -> dict[str, str]:
    users = Users(request.app.state.engine)
    await users.end_session(request.cookies.get(SESSION_COOKIE, ""))
    response.delete_cookie(SESSION_COOKIE)
    return {}


@router.get("/api/me")
async def get_me(request: Request) -> dict[str, str]:
    return {"email": request.state.email}
