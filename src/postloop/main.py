import logging
import re
import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy import Engine, text
from starlette.exceptions import HTTPException

from postloop.config import Settings, get_settings
from postloop.db.session import get_engine
from postloop.domain.errors import UserFacingError
from postloop.jobs.app import queue
from postloop.web.csrf import verify_csrf
from postloop.web.deps import SESSION_DAYS, Redirect
from postloop.web.routes import auth, dev, media, team
from postloop.web.templating import render

WEB = Path(__file__).parent / "web"


class HideLoginSecret(logging.Filter):
    """R5: the one-time secret of a login link must not appear in the access log."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(
                re.sub(r"token=[\w-]+", "token=***", a) if isinstance(a, str) else a
                for a in record.args
            )
        return True


logging.getLogger("uvicorn.access").addFilter(HideLoginSecret())


def create_app(settings: Settings | None = None, engine: Engine | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        with queue.open():  # routes hand work to the worker (task.defer)
            yield

    # verify_csrf: every write on every route
    app = FastAPI(title="postloop", dependencies=[Depends(verify_csrf)], lifespan=lifespan)
    app.state.engine = engine or get_engine()
    app.state.settings = settings
    secure = settings.public_base_url.startswith("https")

    @app.middleware("http")
    async def cookies(request: Request, call_next):  # type: ignore[no-untyped-def]
        request.state.csrf = request.cookies.get("csrf") or secrets.token_urlsafe(24)
        resp: Response = await call_next(request)
        if "csrf" not in request.cookies:
            resp.set_cookie(
                "csrf", request.state.csrf, httponly=True, samesite="lax", secure=secure
            )
        # Login and every request of a valid session (re)set the cookie: 30 days, sliding.
        session = getattr(request.state, "session_secret", None)
        logout = any(c.startswith("session=") for c in resp.headers.getlist("set-cookie"))
        if session and not logout:
            resp.set_cookie(
                "session",
                session,
                max_age=SESSION_DAYS * 86400,
                httponly=True,
                samesite="lax",
                secure=secure,
            )
        return resp

    app.include_router(auth.router)
    app.include_router(team.router)
    app.include_router(media.router)

    @app.exception_handler(Redirect)
    def redirect(request: Request, exc: Redirect) -> RedirectResponse:
        return RedirectResponse(exc.to, status_code=303)

    if settings.fake_mode:  # the outbox page exists only with stand-ins
        app.include_router(dev.router)
    app.mount("/static", StaticFiles(directory=WEB / "static"), name="static")

    @app.exception_handler(UserFacingError)
    def user_error(request: Request, exc: UserFacingError) -> HTMLResponse:
        return render(request, "error.html", exc.status, err=exc)

    @app.exception_handler(HTTPException)
    def http_error(request: Request, exc: HTTPException) -> HTMLResponse:
        err = UserFacingError(
            "error.what.unexpected", "error.tried.unexpected", "error.todo.unexpected"
        )
        if exc.status_code in (404, 405):
            err = UserFacingError(
                "error.what.notfound", "error.tried.notfound", "error.todo.notfound"
            )
        return render(request, "error.html", exc.status_code, err=err)

    @app.exception_handler(RequestValidationError)
    def incomplete(request: Request, exc: RequestValidationError) -> HTMLResponse:
        err = UserFacingError("error.what.form", "error.tried.form", "error.todo.form")
        return render(request, "error.html", 422, err=err)

    @app.exception_handler(Exception)
    def unexpected(request: Request, exc: Exception) -> HTMLResponse:
        err = UserFacingError(
            "error.what.unexpected", "error.tried.unexpected", "error.todo.unexpected", repr(exc)
        )
        return render(request, "error.html", 500, err=err)

    @app.get("/healthz")
    def healthz() -> JSONResponse:
        try:
            with get_engine().connect() as conn:
                conn.execute(text("SELECT 1"))
                alive = conn.scalar(
                    text(
                        "SELECT now() - last_run_at < interval '5 minutes' "
                        "FROM worker_heartbeat WHERE name = 'heartbeat'"
                    )
                )
        except Exception as exc:
            return JSONResponse({"status": "error", "details": type(exc).__name__}, status_code=503)
        if not alive:
            return JSONResponse({"status": "error", "details": "worker"}, status_code=503)
        return JSONResponse({"status": "ok"})

    return app


app = create_app()
