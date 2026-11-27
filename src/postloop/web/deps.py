import hashlib
import secrets
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import timedelta

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from postloop.domain.errors import UserFacingError
from postloop.models import Membership, User, UserSession, Workspace
from postloop.wiring import Ports, build_ports

SESSION_DAYS = 30


class Redirect(Exception):
    def __init__(self, to: str) -> None:
        self.to = to


def sha256(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def new_secret() -> str:
    return secrets.token_urlsafe(32)


def get_db(request: Request) -> Iterator[Session]:
    """One transaction per request. Always use it as Depends(get_db, scope="function"): only then
    the commit happens before the response is sent, and a failed commit reaches the user."""
    with Session(request.app.state.engine) as s, s.begin():
        yield s


def get_ports(request: Request) -> Ports:
    app = request.app
    if not hasattr(app.state, "ports"):
        app.state.ports = build_ports(app.state.settings, app.state.engine)
    ports: Ports = app.state.ports
    return ports


def current_session(
    request: Request,
    db: Session = Depends(get_db, scope="function"),
    ports: Ports = Depends(get_ports),
) -> UserSession:
    token = request.cookies.get("session")
    now = ports.clock.now()
    row = db.scalar(select(UserSession).where(UserSession.token_hash == sha256(token or "")))
    if row is None or row.expires_at <= now:
        raise Redirect("/login")
    row.expires_at = now + timedelta(days=SESSION_DAYS)  # sliding
    request.state.session_secret = token  # the middleware in main.py renews the cookie as well
    return row


def current_user(
    sess: UserSession = Depends(current_session), db: Session = Depends(get_db, scope="function")
) -> User:
    return db.get_one(User, sess.user_id)


@dataclass
class Auth:
    user: User
    workspace: Workspace
    role: str
    workspaces: list[Workspace]


def current_workspace(
    sess: UserSession = Depends(current_session),
    user: User = Depends(current_user),
    db: Session = Depends(get_db, scope="function"),
) -> Auth:
    rows = db.execute(
        select(Workspace, Membership.role)
        .join(Membership, Membership.workspace_id == Workspace.id)
        .where(Membership.user_id == user.id)
        .order_by(Workspace.created_at)
    ).all()
    if not rows:
        raise Redirect("/welcome")
    active = next((r for r in rows if r[0].id == sess.workspace_id), rows[0])
    sess.workspace_id = active[0].id
    return Auth(user, active[0], active[1], [r[0] for r in rows])


def require_role(*roles: str) -> Callable[..., Auth]:
    def check(auth: Auth = Depends(current_workspace)) -> Auth:
        if auth.role not in roles:
            raise UserFacingError(
                "error.what.forbidden", "error.tried.forbidden", "error.todo.forbidden", status=403
            )
        return auth

    return check
