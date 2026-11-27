import secrets
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from postloop.domain.errors import UserFacingError
from postloop.ports import SIGNED_LINK_TTL
from postloop.ports.types import Provider
from postloop.secrets import SecretBox
from postloop.services import connections, instagram
from postloop.web.deps import Auth, get_db, get_ports, new_secret, require_role
from postloop.web.templating import render
from postloop.wiring import Ports

router = APIRouter()
owner = require_role("owner")  # connections belong to the owner (ARCHITEKTUR.md section 11)
AI: Provider = "anthropic"  # the one provider so far; the choice of providers comes with M6
STATE_COOKIE = "ig_state"  # ties Meta's answer to the login this browser started
STATE_MINUTES = 10


@router.get("/settings", response_class=HTMLResponse)
def settings(
    request: Request,
    auth: Auth = Depends(owner),
    db: Session = Depends(get_db, scope="function"),
    ports: Ports = Depends(get_ports),
) -> HTMLResponse:
    conn = connections.get(db, auth.workspace.id, AI)
    checked = conn.last_checked_at if conn else None
    ig = instagram.get(db, auth.workspace.id)
    zone = ZoneInfo(auth.workspace.timezone)
    return render(
        request,
        "settings.html",
        auth=auth,
        conn=conn,
        checked=checked.astimezone(zone) if checked else None,
        ig=ig,
        ig_checked=ig.last_checked_at.astimezone(zone) if ig and ig.last_checked_at else None,
        ig_picture=(
            ports.storage.signed_url(ig.picture_key, SIGNED_LINK_TTL)
            if ig and ig.picture_key
            else None
        ),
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


def _callback_url(request: Request) -> str:
    base: str = request.app.state.settings.public_base_url
    return f"{base}/settings/instagram/callback"


@router.post("/settings/instagram/connect")
def connect_instagram(
    request: Request, auth: Auth = Depends(owner), ports: Ports = Depends(get_ports)
) -> RedirectResponse:
    """Sends the owner to Meta's login page and remembers which login this browser started."""
    state = new_secret()
    to = ports.instagram.login_url(state, _callback_url(request))
    response = RedirectResponse(to, status_code=303)
    response.set_cookie(
        STATE_COOKIE,
        state,
        max_age=STATE_MINUTES * 60,
        path="/settings/instagram",
        httponly=True,
        samesite="lax",  # must come along when Meta sends the browser back
        secure=request.app.state.settings.public_base_url.startswith("https"),
    )
    return response


@router.get("/settings/instagram/callback")
def instagram_callback(
    request: Request,
    code: str = "",
    state: str = "",
    error: str = "",
    auth: Auth = Depends(owner),
    db: Session = Depends(get_db, scope="function"),
    ports: Ports = Depends(get_ports),
) -> RedirectResponse:
    """Where Meta sends the browser back to. Anyone can call this address with made-up values,
    so nothing happens unless `state` is the one this browser was given a moment ago."""
    if error:  # cancelled, or not everything allowed: nothing to do, so nothing to protect
        raise UserFacingError(
            "instagram.denied.what", "instagram.denied.tried", "instagram.denied.todo", status=200
        )
    expected = request.cookies.get(STATE_COOKIE, "")
    if not code or not expected or not secrets.compare_digest(state, expected):
        raise UserFacingError(
            "instagram.state.what", "instagram.state.tried", "instagram.state.todo", status=400
        )
    instagram.connect(
        db,
        ports.instagram,
        SecretBox(request.app.state.settings),
        ports.storage,
        ports.clock.now(),
        auth.workspace.id,
        auth.user.id,
        code,
        _callback_url(request),
    )
    response = RedirectResponse("/settings", status_code=303)
    response.delete_cookie(STATE_COOKIE, path="/settings/instagram")
    return response


@router.post("/settings/instagram/disconnect")
def disconnect_instagram(
    auth: Auth = Depends(owner),
    db: Session = Depends(get_db, scope="function"),
    ports: Ports = Depends(get_ports),
) -> RedirectResponse:
    instagram.disconnect(db, ports.storage, auth.workspace.id, auth.user.id)
    return RedirectResponse("/settings", status_code=303)
