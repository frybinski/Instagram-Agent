from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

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


def _own_callback(request: Request, redirect_uri: str) -> str:
    """The practice login only ever sends the browser back into this app."""
    if redirect_uri != f"{request.app.state.settings.public_base_url}/settings/instagram/callback":
        raise HTTPException(404)
    return redirect_uri


@router.get("/dev/instagram-login", response_class=HTMLResponse)
def instagram_login(request: Request, state: str, redirect_uri: str) -> HTMLResponse:
    """Stands in for Meta's login page (FakeInstagram.login_url leads here)."""
    _own_callback(request, redirect_uri)
    return render(request, "dev_instagram_login.html", state=state, redirect_uri=redirect_uri)


@router.get("/dev/instagram-login/answer")
def instagram_login_answer(
    request: Request, state: str, redirect_uri: str, outcome: str = "allow", account: str = ""
) -> RedirectResponse:
    """Sends the browser back the way Meta would: with a code, or with an error."""
    answers = {
        "allow": {"code": f"fake-code:{account.strip()}" if account.strip() else "fake-code"},
        "none": {"code": "fake-none"},
        "several": {"code": "fake-several"},
        "cancel": {"error": "access_denied", "error_reason": "user_denied"},
    }
    if outcome not in answers:
        raise HTTPException(404)
    query = urlencode({**answers[outcome], "state": state})
    return RedirectResponse(f"{_own_callback(request, redirect_uri)}?{query}", status_code=303)
