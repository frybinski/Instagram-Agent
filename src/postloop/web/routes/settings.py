from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from postloop.ports.types import Provider
from postloop.secrets import SecretBox
from postloop.services import connections
from postloop.web.deps import Auth, get_db, get_ports, require_role
from postloop.web.templating import render
from postloop.wiring import Ports

router = APIRouter()
owner = require_role("owner")  # connections belong to the owner (ARCHITEKTUR.md section 11)
AI: Provider = "anthropic"  # the one provider so far; the choice of providers comes with M6


@router.get("/settings", response_class=HTMLResponse)
def settings(
    request: Request,
    auth: Auth = Depends(owner),
    db: Session = Depends(get_db, scope="function"),
    ports: Ports = Depends(get_ports),
) -> HTMLResponse:
    conn = connections.get(db, auth.workspace.id, AI)
    checked = conn.last_checked_at if conn else None
    return render(
        request,
        "settings.html",
        auth=auth,
        conn=conn,
        checked=checked.astimezone(ZoneInfo(auth.workspace.timezone)) if checked else None,
        spent=connections.spent_this_month(db, auth.workspace.id, ports.clock.now()),
        unanswered=connections.unanswered_this_month(db, auth.workspace.id, ports.clock.now()),
    )


@router.post("/settings/ai")
def save_key(
    request: Request,
    secret: str = Form(),
    auth: Auth = Depends(owner),
    db: Session = Depends(get_db, scope="function"),
    ports: Ports = Depends(get_ports),
) -> RedirectResponse:
    box = SecretBox(request.app.state.settings)
    now = ports.clock.now()
    connections.save_key(db, ports.models, box, now, auth.workspace.id, AI, secret, auth.user.id)
    return RedirectResponse("/settings", status_code=303)


@router.post("/settings/ai/check")
def check_key(
    request: Request,
    auth: Auth = Depends(owner),
    db: Session = Depends(get_db, scope="function"),
    ports: Ports = Depends(get_ports),
) -> RedirectResponse:
    box = SecretBox(request.app.state.settings)
    connections.recheck(db, ports.models, box, ports.clock.now(), auth.workspace.id, AI)
    return RedirectResponse("/settings", status_code=303)


@router.post("/settings/ai/remove")
def remove_key(
    auth: Auth = Depends(owner), db: Session = Depends(get_db, scope="function")
) -> RedirectResponse:
    connections.remove(db, auth.workspace.id, AI, auth.user.id)
    return RedirectResponse("/settings", status_code=303)
