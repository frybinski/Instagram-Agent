from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import Engine, text

from postloop.config import Settings, get_settings
from postloop.db.session import get_engine
from postloop.domain.errors import UserFacingError
from postloop.web.routes import dev
from postloop.web.texts.de import t

WEB = Path(__file__).parent / "web"
templates = Jinja2Templates(directory=WEB / "templates")
templates.env.globals["t"] = t


def create_app(settings: Settings | None = None, engine: Engine | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="postloop")
    app.state.engine = engine or get_engine()
    if settings.fake_mode:  # the outbox page exists only with stand-ins
        app.include_router(dev.router)
    app.mount("/static", StaticFiles(directory=WEB / "static"), name="static")

    @app.exception_handler(UserFacingError)
    def user_error(request: Request, exc: UserFacingError) -> HTMLResponse:
        return templates.TemplateResponse(request, "error.html", {"err": exc}, status_code=400)

    @app.exception_handler(Exception)
    def unexpected(request: Request, exc: Exception) -> HTMLResponse:
        err = UserFacingError(
            "error.what.unexpected", "error.tried.unexpected", "error.todo.unexpected", repr(exc)
        )
        return templates.TemplateResponse(request, "error.html", {"err": err}, status_code=500)

    @app.get("/healthz")
    def healthz() -> JSONResponse:
        try:
            with get_engine().connect() as conn:
                conn.execute(text("SELECT 1"))
        except Exception as exc:
            return JSONResponse({"status": "error", "details": type(exc).__name__}, status_code=503)
        return JSONResponse({"status": "ok"})

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request) -> HTMLResponse:
        return templates.TemplateResponse(request, "home.html")

    return app


app = create_app()
