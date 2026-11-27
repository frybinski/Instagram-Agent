from pathlib import Path

from fastapi import Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from postloop.learning.schema import text_key
from postloop.web.texts.de import t

templates = Jinja2Templates(directory=Path(__file__).parent / "templates")
templates.env.globals["t"] = t
# German word for a schema value; test_texts checks that every value has one.
templates.env.globals["schema_text"] = lambda feature, value: t(text_key(feature, value))


def render(request: Request, name: str, status: int = 200, **ctx: object) -> HTMLResponse:
    return templates.TemplateResponse(
        request, name, {"csrf_token": getattr(request.state, "csrf", ""), **ctx}, status_code=status
    )
