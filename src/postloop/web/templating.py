from pathlib import Path

from fastapi import Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from postloop.web.texts.de import t

templates = Jinja2Templates(directory=Path(__file__).parent / "templates")
templates.env.globals["t"] = t


def render(request: Request, name: str, status: int = 200, **ctx: object) -> HTMLResponse:
    return templates.TemplateResponse(
        request, name, {"csrf_token": getattr(request.state, "csrf", ""), **ctx}, status_code=status
    )
