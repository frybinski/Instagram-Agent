from datetime import timedelta

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from postloop.db.audit import write_audit
from postloop.domain.errors import UserFacingError
from postloop.models import LoginToken, Membership, User, UserSession, Workspace
from postloop.web.csrf import verify_csrf
from postloop.web.deps import (
    SESSION_DAYS,
    Auth,
    current_session,
    current_user,
    current_workspace,
    get_db,
    get_ports,
    new_secret,
    sha256,
)
from postloop.web.templating import render
from postloop.web.texts.de import t
from postloop.wiring import Ports

router = APIRouter(dependencies=[Depends(verify_csrf)])
LINK_MINUTES = 15
MAX_PER_EMAIL = 5  # per 15 minutes
MAX_PER_IP = 20  # per hour


def valid_email(email: str) -> bool:
    return "@" in email and len(email) <= 320


def issue_link(
    request: Request, db: Session, ports: Ports, email: str, invited_to: str | None = None
) -> None:
    """Mails a login link, unless this address or this client already got too many."""
    now, secret = ports.clock.now(), new_secret()
    ip = request.client.host if request.client else ""
    sent_email = db.scalar(
        select(func.count()).where(
            LoginToken.email == email, LoginToken.created_at > now - timedelta(minutes=15)
        )
    )
    sent_ip = db.scalar(
        select(func.count()).where(
            LoginToken.ip == ip, LoginToken.created_at > now - timedelta(hours=1)
        )
    )
    # Over the limit: say nothing different, just send no mail (does not reveal anything).
    if (sent_email or 0) >= MAX_PER_EMAIL or (sent_ip or 0) >= MAX_PER_IP:
        return
    db.add(
        LoginToken(
            email=email,
            ip=ip,
            token_hash=sha256(secret),
            created_at=now,
            expires_at=now + timedelta(minutes=LINK_MINUTES),
        )
    )
    link = f"{request.app.state.settings.public_base_url}/login/verify?token={secret}"
    if invited_to:
        ports.mailer.send(
            email, t("invite.mail.subject"), t("invite.mail.text", shop=invited_to, link=link)
        )
    else:
        ports.mailer.send(email, t("login.mail.subject"), t("login.mail.text", link=link))


@router.get("/login", response_class=HTMLResponse)
def login_form(request: Request) -> HTMLResponse:
    return render(request, "login.html")


@router.post("/login", response_class=HTMLResponse)
def login_submit(
    request: Request,
    email: str = Form(),
    db: Session = Depends(get_db, scope="function"),
    ports: Ports = Depends(get_ports),
) -> HTMLResponse:
    email = email.strip().lower()
    if not valid_email(email):
        return render(request, "login.html", status=422, error="login.error.email")
    issue_link(request, db, ports, email)
    return render(request, "login_sent.html")


@router.get("/login/verify", response_class=HTMLResponse)
def verify_form(request: Request, token: str = "") -> HTMLResponse:
    # Opening the link changes nothing: mail scanners that prefetch links must not use it up.
    return render(request, "login_verify.html", token=token)


@router.post("/login/verify")
def verify_submit(
    request: Request,
    token: str = Form(),
    db: Session = Depends(get_db, scope="function"),
    ports: Ports = Depends(get_ports),
) -> RedirectResponse:
    now = ports.clock.now()
    row = db.scalar(
        select(LoginToken).where(LoginToken.token_hash == sha256(token)).with_for_update()
    )
    if row is None or row.used_at is not None or row.expires_at <= now:
        raise UserFacingError(
            "login.error.link_what", "login.error.link_tried", "login.error.link_todo", status=410
        )
    row.used_at = now
    user = db.scalar(select(User).where(User.email == row.email))
    if user is None:
        user = User(email=row.email)
        db.add(user)
        db.flush()
    secret = new_secret()
    db.add(
        UserSession(
            token_hash=sha256(secret),
            user_id=user.id,
            expires_at=now + timedelta(days=SESSION_DAYS),
        )
    )
    request.state.session_secret = secret  # the middleware in main.py sets the cookie
    return RedirectResponse("/", status_code=303)


@router.get("/welcome", response_class=HTMLResponse)
def welcome_form(request: Request, user: User = Depends(current_user)) -> HTMLResponse:
    return render(request, "welcome.html")


@router.post("/welcome")
def welcome_submit(
    name: str = Form(),
    user: User = Depends(current_user),
    sess: UserSession = Depends(current_session),
    db: Session = Depends(get_db, scope="function"),
) -> RedirectResponse:
    ws = Workspace(name=name.strip()[:200] or user.email)
    db.add(ws)
    db.flush()
    db.add(Membership(workspace_id=ws.id, user_id=user.id, role="owner"))
    sess.workspace_id = ws.id
    write_audit(db, ws.id, "workspace.created", "workspace", ws.id, actor_user_id=user.id)
    return RedirectResponse("/", status_code=303)


@router.post("/logout")
def logout(
    sess: UserSession = Depends(current_session), db: Session = Depends(get_db, scope="function")
) -> RedirectResponse:
    db.delete(sess)
    resp = RedirectResponse("/login", status_code=303)
    resp.delete_cookie("session")
    return resp


@router.post("/switch")
def switch(
    workspace_id: str = Form(),
    auth: Auth = Depends(current_workspace),
    sess: UserSession = Depends(current_session),
) -> RedirectResponse:
    chosen = next((w for w in auth.workspaces if str(w.id) == workspace_id), None)
    if chosen:  # only workspaces the user belongs to
        sess.workspace_id = chosen.id
    return RedirectResponse("/", status_code=303)


@router.get("/", response_class=HTMLResponse)
def home(request: Request, auth: Auth = Depends(current_workspace)) -> HTMLResponse:
    return render(request, "home.html", auth=auth)
