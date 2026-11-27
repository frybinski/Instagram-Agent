import uuid

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from postloop.db.audit import write_audit
from postloop.domain.errors import UserFacingError
from postloop.models import Membership, User
from postloop.web.csrf import verify_csrf
from postloop.web.deps import Auth, get_db, get_ports, require_role
from postloop.web.routes.auth import issue_link, valid_email
from postloop.web.templating import render
from postloop.wiring import Ports

router = APIRouter(dependencies=[Depends(verify_csrf)])
owner = require_role("owner")


@router.get("/team", response_class=HTMLResponse)
def team(
    request: Request, auth: Auth = Depends(owner), db: Session = Depends(get_db, scope="function")
) -> HTMLResponse:
    members = db.execute(
        select(Membership.id, User.email, Membership.role)
        .join(User, User.id == Membership.user_id)
        .where(Membership.workspace_id == auth.workspace.id)
        .order_by(User.email)
    ).all()
    return render(request, "team.html", auth=auth, members=members)


@router.post("/team/invite")
def invite(
    request: Request,
    email: str = Form(),
    auth: Auth = Depends(owner),
    db: Session = Depends(get_db, scope="function"),
    ports: Ports = Depends(get_ports),
) -> RedirectResponse:
    email = email.strip().lower()
    if not valid_email(email):
        raise UserFacingError(
            "team.invite.error_what",
            "team.invite.error_tried",
            "team.invite.error_todo",
            status=422,
        )
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(email=email)
        db.add(user)
        db.flush()
    if (
        db.scalar(
            select(Membership).where(
                Membership.workspace_id == auth.workspace.id, Membership.user_id == user.id
            )
        )
        is None
    ):
        db.add(Membership(workspace_id=auth.workspace.id, user_id=user.id, role="approver"))
        write_audit(db, auth.workspace.id, "member.invited", "user", user.id, auth.user.id)
        issue_link(request, db, ports, email, invited_to=auth.workspace.name)
    return RedirectResponse("/team", status_code=303)


@router.post("/team/{membership_id}/remove")
def remove(
    membership_id: uuid.UUID,
    auth: Auth = Depends(owner),
    db: Session = Depends(get_db, scope="function"),
) -> RedirectResponse:
    m = db.scalar(
        select(Membership).where(
            Membership.id == membership_id,
            Membership.workspace_id == auth.workspace.id,  # R4
            Membership.role == "approver",  # the owner cannot be removed
        )
    )
    if m:
        write_audit(db, auth.workspace.id, "member.removed", "user", m.user_id, auth.user.id)
        db.delete(m)
    return RedirectResponse("/team", status_code=303)
