"""Small HTTP API around the same runner. Meant for one user or a trusted network."""

import asyncio
import hmac
import os
from collections.abc import AsyncIterator, Coroutine
from contextlib import asynccontextmanager
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, ConfigDict, Field

from . import __version__
from .config import Budget, ConfigError
from .export import to_html, to_markdown
from .models import Approval, Report
from .runner import Mode, RunError, Runner

MAX_ACTIVE_RUNS = 4


class Limits(BaseModel):
    """Upper bounds keep one request from spending without limit."""

    model_config = ConfigDict(extra="forbid")

    max_model_calls: int = Field(14, ge=1, le=40)
    max_tokens: int = Field(200_000, ge=1_000, le=500_000)
    max_pages: int = Field(8, ge=1, le=20)
    max_seconds: int = Field(900, ge=10, le=3600)


class NewRun(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field("", max_length=500)
    urls: list[str] = Field([], max_length=20)
    mode: Mode = "live"
    limits: Limits = Limits()  # type: ignore[call-arg]


def create_app(runner: Runner) -> FastAPI:
    active: dict[str, asyncio.Task[Any]] = {}

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        for task in active.values():
            task.cancel()  # the checkpoint stays; POST /runs/{id}/resume continues
        await asyncio.gather(*active.values(), return_exceptions=True)
        runner.close()

    def authorise(request: Request) -> None:
        token = os.environ.get("BELEGT_API_TOKEN", "")
        if token:
            given = request.headers.get("authorization", "")
            if not hmac.compare_digest(given.encode(), f"Bearer {token}".encode()):
                raise HTTPException(401, "missing or wrong token")
        elif request.url.hostname not in ("127.0.0.1", "localhost", "testserver"):
            # Without a token only local names are served, which stops DNS rebinding.
            raise HTTPException(403, "set BELEGT_API_TOKEN to use another host name")

    app = FastAPI(
        title="belegt", version=__version__, lifespan=lifespan, dependencies=[Depends(authorise)]
    )

    @app.exception_handler(RunError)
    async def run_error(_: Request, exc: RunError) -> JSONResponse:
        missing = str(exc).startswith("There is no run")
        return JSONResponse({"detail": str(exc)}, 404 if missing else 409)

    @app.exception_handler(ConfigError)
    async def config_error(_: Request, exc: ConfigError) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, 422)

    def background(run_id: str, work: Coroutine[Any, Any, Any]) -> None:
        task = asyncio.create_task(work)
        active[run_id] = task

        def done(finished: asyncio.Task[Any]) -> None:
            active.pop(run_id, None)
            if not finished.cancelled():
                finished.exception()  # already stored as the run's reason

        task.add_done_callback(done)

    def reserve(run_id: str | None = None) -> None:
        if run_id in active:
            raise HTTPException(409, "this run is already being worked on")
        if len(active) >= MAX_ACTIVE_RUNS:
            raise HTTPException(429, "too many active runs")

    @app.post("/runs", status_code=202)
    async def start(body: NewRun) -> dict[str, str]:
        reserve()
        run_id = runner.create(
            body.question, body.urls, Budget(**body.limits.model_dump()), body.mode
        )
        background(run_id, runner.execute(run_id))
        return {"id": run_id, "status": "running"}

    @app.get("/runs")
    async def list_runs() -> list[dict[str, Any]]:
        return runner.store.list_runs()

    @app.get("/runs/{run_id}")
    async def show(run_id: str) -> dict[str, Any]:
        return {**runner.get(run_id), "usage": runner.store.usage(run_id)}

    @app.get("/runs/{run_id}/events")
    async def events(run_id: str) -> list[dict[str, Any]]:
        runner.get(run_id)
        return runner.store.events(run_id)

    @app.post("/runs/{run_id}/resume", status_code=202)
    async def resume(run_id: str, limits: Limits) -> dict[str, str]:
        reserve(run_id)
        if runner.get(run_id)["status"] not in ("running", "failed", "paused"):
            raise RunError(f"Run {run_id} cannot be resumed.")
        background(run_id, runner.resume(run_id, limits.model_dump()))
        return {"id": run_id, "status": "running"}

    @app.post("/runs/{run_id}/approval")
    async def decide(run_id: str, approval: Approval) -> dict[str, Any]:
        return await runner.decide(run_id, approval)

    @app.get("/runs/{run_id}/report.{suffix}")
    async def report(run_id: str, suffix: Annotated[str, Field(pattern="^(md|html)$")]) -> Response:
        run = runner.get(run_id)
        if run["status"] != "published":
            raise RunError(f"Run {run_id} is {run['status']}, there is no published report.")
        document = Report.model_validate(run["report"])
        if suffix == "md":
            return PlainTextResponse(to_markdown(document), media_type="text/markdown")
        return HTMLResponse(to_html(document))

    return app
