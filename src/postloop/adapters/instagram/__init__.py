"""Instagram through Meta's Unified Login (ADR 0005). Every address, parameter and error code
here comes from docs/api-notes/instagram-lesen.md.

Built so far: login, token and account (M2-02). Reading and publishing follow in M2-03 and M4.
Meta wants secrets in the query string, so no exception of the HTTP library leaves this module:
its text would carry the address, and tracebacks are not redacted.
"""

from datetime import timedelta
from typing import Any
from urllib.parse import urlencode

import httpx

from postloop.config import Settings
from postloop.domain.errors import TemporaryError, TokenExpiredError, UserFacingError
from postloop.ports import Clock
from postloop.ports.types import Account, TokenBundle
from postloop.secrets import redact

VERSION = "v27.0"
GRAPH = f"https://graph.facebook.com/{VERSION}"
LOGIN = "https://www.facebook.com/dialog/oauth"
MAX_PICTURE = 2 * 1024 * 1024
LATER = {1, 2, 4, 17, 32, 341, 368, 613, 80002}  # outage or call limit: try again later
RECONNECT = {10, 102, 190, *range(200, 300)}  # token or permission gone: connect again


class MetaInstagram:
    def __init__(self, settings: Settings, clock: Clock, http: httpx.Client | None = None) -> None:
        if settings.fake_mode:
            raise RuntimeError("the real Instagram client is not built with FAKE_MODE=1")
        self.settings, self.clock = settings, clock
        self.http = http or httpx.Client(timeout=10.0)

    def _get(self, url: str, params: dict[str, str]) -> dict[str, Any]:
        try:
            response = self.http.get(url, params=params)
            data = response.json()
        except (httpx.HTTPError, ValueError) as exc:  # no answer, or not the expected kind
            raise TemporaryError(
                "instagram.unreachable.what",
                "instagram.unreachable.tried",
                "instagram.unreachable.todo",
                type(exc).__name__,
            ) from None
        error = data.get("error") if isinstance(data, dict) else {"message": "unexpected answer"}
        if error is None and response.status_code < 400:
            return data  # type: ignore[no-any-return]
        error = error if isinstance(error, dict) else {}
        code = error.get("code")
        if code in LATER:
            raise TemporaryError(
                "instagram.unreachable.what",
                "instagram.unreachable.tried",
                "instagram.unreachable.todo",
                f"Meta {code}",
            )
        if code in RECONNECT or error.get("type") == "OAuthException":
            raise TokenExpiredError
        raise UserFacingError(
            "instagram.failed.what",
            "instagram.failed.tried",
            "instagram.failed.todo",
            redact(f"Meta {code}/{error.get('error_subcode')}: {error.get('message')}")[:300],
            status=502,
        )

    # --- login ------------------------------------------------------------
    def login_url(self, state: str, redirect_uri: str) -> str:
        s = self.settings
        if not (s.meta_app_id and s.meta_app_secret and s.meta_config_id):
            raise UserFacingError(
                "instagram.setup.what", "instagram.setup.tried", "instagram.setup.todo", status=503
            )
        query = {
            "client_id": s.meta_app_id,
            "config_id": s.meta_config_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "state": state,
            "prompt": "login",  # always offers both ways in: Instagram and Facebook
        }
        return f"{LOGIN}?{urlencode(query)}"

    def exchange_code(self, code: str, redirect_uri: str) -> TokenBundle:
        refused = UserFacingError(
            "instagram.exchange.what", "instagram.exchange.tried", "instagram.exchange.todo"
        )
        query = {
            "client_id": self.settings.meta_app_id,
            "client_secret": self.settings.meta_app_secret,
            "redirect_uri": redirect_uri,
            "code": code,
        }
        try:
            data = self._get(f"{GRAPH}/oauth/access_token", query)
        except TokenExpiredError:  # Meta's answer to a code that is wrong, old or used twice
            raise refused from None
        token, seconds = data.get("access_token"), data.get("expires_in")
        if not isinstance(token, str) or not token:
            raise refused
        if isinstance(seconds, int) and seconds > 0:
            return TokenBundle(token, self.clock.now() + timedelta(seconds=seconds))
        return TokenBundle(token, None)  # absent or 0: the token does not expire

    # --- account ----------------------------------------------------------
    def _accounts(self, token: str) -> list[dict[str, Any]]:
        """The Instagram accounts the user shared with the app at login."""
        query = {"fields": "id,username", "access_token": token}
        rows = self._get(f"{GRAPH}/me/assigned_instagram_accounts", query).get("data")
        rows = rows if isinstance(rows, list) else []
        return [r for r in rows if isinstance(r, dict) and str(r.get("id", "")).isdigit()]

    def _picture(self, token: str, account_id: str) -> bytes | None:
        try:
            query = {"fields": "profile_picture_url", "access_token": token}
            url = self._get(f"{GRAPH}/{account_id}", query).get("profile_picture_url")
            if not isinstance(url, str) or not url.startswith("https://"):
                return None
            response = self.http.get(url)
            fits = response.status_code == 200 and len(response.content) <= MAX_PICTURE
            return response.content if fits else None
        except (UserFacingError, TokenExpiredError, httpx.HTTPError):
            return None  # the connection is worth having without the picture

    def get_account(self, token: str) -> Account:
        accounts = self._accounts(token)
        if not accounts:
            raise UserFacingError(
                "instagram.noaccount.what", "instagram.noaccount.tried", "instagram.noaccount.todo"
            )
        if len(accounts) > 1:
            raise UserFacingError(
                "instagram.several.what", "instagram.several.tried", "instagram.several.todo"
            )
        account_id = str(accounts[0]["id"])
        username = str(accounts[0].get("username") or account_id)
        return Account(account_id, username, self._picture(token, account_id))

    def refresh_token(self, token: str) -> TokenBundle:
        """Nothing to renew with Unified Login: checks that the token still works and that the
        account is still shared with the app."""
        if not self._accounts(token):
            raise TokenExpiredError
        return TokenBundle(token, None)
