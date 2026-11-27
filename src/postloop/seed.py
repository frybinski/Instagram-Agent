"""Demo data: workspace "Demo-Shop" with an owner and an approver. Repeatable. FAKE_MODE only."""

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from postloop.config import get_settings
from postloop.db.audit import write_audit
from postloop.db.session import get_engine
from postloop.models import Membership, User, Workspace

DEMO_SHOP = "Demo-Shop"
MEMBERS = [("demo-inhaber@example.com", "owner"), ("demo-freigeber@example.com", "approver")]


def seed(engine: Engine) -> None:
    with Session(engine) as s, s.begin():
        ws = s.scalar(select(Workspace).where(Workspace.name == DEMO_SHOP))
        if ws is None:
            ws = Workspace(name=DEMO_SHOP)
            s.add(ws)
            s.flush()
            write_audit(s, ws.id, "workspace.created", "workspace", ws.id, note="seed")
        for email, role in MEMBERS:
            user = s.scalar(select(User).where(User.email == email)) or User(email=email)
            s.add(user)
            s.flush()
            has = s.scalar(
                select(Membership).where(
                    Membership.workspace_id == ws.id, Membership.user_id == user.id
                )
            )
            if has is None:
                s.add(Membership(workspace_id=ws.id, user_id=user.id, role=role))


if __name__ == "__main__":
    if get_settings().fake_mode:
        seed(get_engine())
        print("Demo data ready.")
    else:
        print("FAKE_MODE is off: no demo data.")
