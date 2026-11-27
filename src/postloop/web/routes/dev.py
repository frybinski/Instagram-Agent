from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

router = APIRouter()


@router.get("/dev/outbox", response_class=HTMLResponse)
def outbox(request: Request) -> HTMLResponse:
    from postloop.adapters.fake.basics import FakeMailer
    from postloop.main import templates

    mails = FakeMailer(request.app.state.engine).sent
    return templates.TemplateResponse(request, "dev_outbox.html", {"mails": mails})
