import secrets
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy import Engine, text

from postloop.config import Settings, get_settings
from postloop.db.session import get_engine
from postloop.domain.errors import UserFacingError
from postloop.web.deps import Redirect
from postloop.web.routes import auth, dev, team
from postloop.web.templating import render

WEB = Path(__file__).parent / "web"


def create_app(settings: Settings | None = None, engine: Engine | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="postloop")
    app.state.engine = engine or get_engine()
    app.state.settings = settings
    secure = settings.public_base_url.startswith("https")

    @app.middleware("http")
    async def csrf_cookie(request: Request, call_next):  # type: ignore[no-untyped-def]
        request.state.csrf = request.cookies.get("csrf") or secrets.token_urlsafe(24)
        resp: Response = await call_next(request)
        if "csrf" not in request.cookies:
            resp.set_cookie(
                "csrf", request.state.csrf, httponly=True, samesite="lax", secure=secure
            )
        return resp

    app.include_router(auth.router)
    app.include_router(team.router)

    @app.exception_handler(Redirect)
    def redirect(request: Request, exc: Redirect) -> RedirectResponse:
        return RedirectResponse(exc.to, status_code=303)

    if settings.fake_mode:  # the outbox page exists only with stand-ins
        app.include_router(dev.router)
    app.mount("/static", StaticFiles(directory=WEB / "static"), name="static")

    @app.exception_handler(UserFacingError)
    def user_error(request: Request, exc: UserFacingError) -> HTMLResponse:
        return render(request, "error.html", exc.status, err=exc)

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
