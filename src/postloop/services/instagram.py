"""The Instagram connection of a workspace (M2-02, ADR 0005): at most one account per workspace,
an account in one workspace only, the token stored encrypted and never shown (R5)."""

import html
import uuid
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from postloop.db.audit import write_audit
from postloop.domain.errors import TemporaryError, TokenExpiredError, UserFacingError
from postloop.domain.imaging import thumbnail
from postloop.models import Connection, Membership, User, Workspace
from postloop.ports import InstagramClient, Mailer, Storage
from postloop.secrets import SecretBox
from postloop.services import connections
from postloop.web.texts.de import t

KIND = "instagram"
CHECK_EVERY = timedelta(hours=20)  # "daily", with room for a run that starts a little early
PICTURE_EDGE = 160


def get(db: Session, workspace_id: uuid.UUID) -> Connection | None:
    return connections.get(db, workspace_id, KIND)


def _picture_key(workspace_id: uuid.UUID) -> str:
    return f"ws/{workspace_id}/instagram/profile.jpg"


def connect(
    db: Session,
    client: InstagramClient,
    box: SecretBox,
    storage: Storage,
    now: datetime,
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
    code: str,
    redirect_uri: str,
) -> Connection:
    """Finishes the login the user started: trades the code for the token and stores it."""
    bundle = client.exchange_code(code, redirect_uri)
    encrypted = box.encrypt(bundle.access_token)
    account = client.get_account(bundle.access_token)
    conn = get(db, workspace_id) or Connection(workspace_id=workspace_id, kind=KIND)
    if conn.external_id not in (None, account.id):
        # posts and numbers already imported belong to the other account
        raise UserFacingError(
            "instagram.other.what", "instagram.other.tried", "instagram.other.todo", status=409
        )
    conn.secret_encrypted, conn.secret_hint = encrypted, ""
    conn.external_id, conn.display_name = account.id, account.username
    conn.status, conn.expires_at, conn.last_checked_at = "ok", bundle.expires_at, now
    try:
        with db.begin_nested():  # the unique index decides, also when two shops race
            db.add(conn)
            db.flush()
    except IntegrityError:
        raise UserFacingError(
            "instagram.taken.what", "instagram.taken.tried", "instagram.taken.todo", status=409
        ) from None
    conn.picture_key = None
    if account.picture:
        try:  # re-encoded: nothing but pixels of an outside file is kept
            key = _picture_key(workspace_id)
            storage.put(key, thumbnail(account.picture, PICTURE_EDGE), "image/jpeg")
            conn.picture_key = key
        except Exception:  # noqa: S110  an unreadable picture: the connection does without
            pass
    write_audit(
        db,
        workspace_id,
        "connection.saved",
        "connection",
        conn.id,
        user_id,
        {"kind": KIND, "account": account.username},
    )
    return conn


def disconnect(db: Session, storage: Storage, workspace_id: uuid.UUID, user_id: uuid.UUID) -> None:
    """Deletes the token. shortcut: the grant at Meta stays until the user removes the app there;
    tell Meta too once a documented call for that is read (M7-03 export and deletion)."""
    conn = get(db, workspace_id)
    if conn is not None and conn.picture_key:
        storage.delete(conn.picture_key)
    connections.remove(db, workspace_id, KIND, user_id)


def due_for_check(db: Session, now: datetime) -> list[uuid.UUID]:
    """Workspaces whose Instagram connection was not checked for about a day. Runs for every
    workspace at once; each check afterwards stays inside its workspace."""
    stale = Connection.last_checked_at.is_(None) | (Connection.last_checked_at < now - CHECK_EVERY)
    return list(db.scalars(select(Connection.workspace_id).where(Connection.kind == KIND, stale)))


def check(
    db: Session,
    client: InstagramClient,
    box: SecretBox,
    mailer: Mailer,
    now: datetime,
    workspace_id: uuid.UUID,
    base_url: str,
) -> None:
    """Asks Instagram whether the stored token still works. When it stopped working, the
    connection is marked and the owners get one mail; a provider that is down changes nothing."""
    conn = get(db, workspace_id)
    if conn is None:
        return
    try:
        bundle = client.refresh_token(box.decrypt(conn.secret_encrypted))
    except TemporaryError:
        return  # not checked: the next run tries again
    except TokenExpiredError:
        if conn.status == "ok":
            conn.status = "expired"
            _ask_to_reconnect(db, mailer, conn, base_url)
            write_audit(db, workspace_id, "connection.expired", "connection", conn.id)
    else:
        conn.status = "ok"
        conn.secret_encrypted = box.encrypt(bundle.access_token)
        conn.expires_at = bundle.expires_at or conn.expires_at
    conn.last_checked_at = now


def _ask_to_reconnect(db: Session, mailer: Mailer, conn: Connection, base_url: str) -> None:
    shop = db.get_one(Workspace, conn.workspace_id).name
    owners = db.scalars(
        select(User.email)
        .join(Membership, Membership.user_id == User.id)
        .where(Membership.workspace_id == conn.workspace_id, Membership.role == "owner")
    )
    link, label = f"{base_url}/settings", t("instagram.mail.button")
    body = t("instagram.mail.body", shop=shop, account=conn.display_name or "")
    paragraphs = "".join(f"<p>{html.escape(part)}</p>" for part in body.split("\n\n"))
    button = (
        f'<p><a href="{html.escape(link)}" style="display:inline-block;padding:12px 20px;'
        f'background:#1c1917;color:#ffffff;border-radius:6px;text-decoration:none">'
        f"{html.escape(label)}</a></p>"
    )
    for email in owners:
        mailer.send(
            email, t("instagram.mail.subject"), f"{body}\n\n{label}: {link}\n", paragraphs + button
        )
