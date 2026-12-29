import re
from typing import Any

from fastapi import APIRouter, HTTPException, Request

from zethus.jobs import Jobs
from zethus.messages import Messages

JOB_ID = re.compile("[0-9]{1,18}")

# The routes are async because the SQLite connection works only in the thread that opened it.
router = APIRouter()


@router.get("/api/jobs")
async def list_jobs(request: Request) -> dict[str, Any]:
    jobs: Jobs = request.app.state.jobs
    return {"jobs": jobs.list_jobs()}


@router.get("/api/jobs/{job_id}")
async def get_job(job_id: str, request: Request) -> dict[str, Any]:
    if not JOB_ID.fullmatch(job_id):
        raise HTTPException(404)
    jobs: Jobs = request.app.state.jobs
    job = jobs.get_job(int(job_id))
    if job is None:
        raise HTTPException(404)
    job["messages"] = Messages(request.app.state.connection, job["id"]).list_messages()
    return job
