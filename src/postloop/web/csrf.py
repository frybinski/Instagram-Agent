import secrets

from fastapi import Request

from postloop.domain.errors import UserFacingError


async def verify_csrf(request: Request) -> None:
    """Double-submit cookie: every write must echo the cookie in a header (HTMX) or form field.
    shortcut: a cookie planted from a sibling subdomain would defeat this; fine on one host."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    sent = request.headers.get("x-csrf-token") or (await request.form()).get("csrf_token")
    cookie = request.cookies.get("csrf", "")
    if not cookie or not isinstance(sent, str) or not secrets.compare_digest(sent, cookie):
        raise UserFacingError("error.what.csrf", "error.tried.csrf", "error.todo.csrf", status=403)
