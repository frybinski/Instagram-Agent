from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, Response

from postloop.web.deps import Auth, current_workspace, get_ports
from postloop.web.templating import render
from postloop.wiring import Ports

router = APIRouter()


@router.get("/dev/outbox", response_class=HTMLResponse)
def outbox(request: Request) -> HTMLResponse:
    from postloop.adapters.fake.basics import FakeMailer

    mails = FakeMailer(request.app.state.engine).sent
    return render(request, "dev_outbox.html", mails=mails)


@router.get("/fake-files/{key:path}")
def fake_file(
    key: str, auth: Auth = Depends(current_workspace), ports: Ports = Depends(get_ports)
) -> Response:
    """Target of the fake storage's links. Not signed like the real ones, so it checks the
    session instead: only files of the user's own workspace (R4)."""
    try:
        if not key.startswith(f"ws/{auth.workspace.id}/"):
            raise KeyError(key)
        data = ports.storage.get(key)
    except (KeyError, ValueError):
        raise HTTPException(404) from None
    return Response(data, media_type="image/jpeg", headers={"Cache-Control": "private"})
