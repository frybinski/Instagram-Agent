from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from postloop.web.templating import render

router = APIRouter()


@router.get("/dev/outbox", response_class=HTMLResponse)
def outbox(request: Request) -> HTMLResponse:
    from postloop.adapters.fake.basics import FakeMailer

    mails = FakeMailer(request.app.state.engine).sent
    return render(request, "dev_outbox.html", mails=mails)
