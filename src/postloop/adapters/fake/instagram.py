import hashlib
import io
import uuid
from datetime import datetime, timedelta
from typing import Literal
from urllib.parse import urlencode

from PIL import Image
from sqlalchemy import Engine

from postloop.adapters.fake.state import State
from postloop.domain.errors import TokenExpiredError, UserFacingError
from postloop.ports import Clock
from postloop.ports.types import (
    Account,
    ContainerRequest,
    ContainerStatus,
    InsightValues,
    MediaPage,
    MediaSummary,
    MediaType,
    TokenBundle,
)

Fault = Literal[
    "timeout_before_publish", "timeout_after_publish", "container_error", "token_expired"
]
MOTIFS = ["produkt", "person", "flatlay", "ort", "detail"]
# Known effects per motif, so the learning code can be checked against ground truth.
MOTIF_EFFECT = {"produkt": 1.0, "person": 1.5, "flatlay": 0.8, "ort": 1.2, "detail": 0.7}
HISTORY_SIZE = 40
PAGE_SIZE = 10
TOKEN = "fake-token"
# What the practice login page can hand over as code, besides "fake-code[:<account name>]".
NO_ACCOUNT, SEVERAL_ACCOUNTS = "fake-none", "fake-several"

__all__ = ["FakeInstagram", "TokenExpiredError"]  # the error moved to the domain; old imports stay


def history_post(i: int) -> tuple[MediaType, str]:
    """Deterministic format and motif of the i-th history post (0 = newest)."""
    h = int(hashlib.sha256(f"post{i}".encode()).hexdigest()[:8], 16)
    kind: MediaType = "REELS" if i % 8 == 7 else "CAROUSEL" if i % 4 == 3 else "IMAGE"
    return kind, MOTIFS[h % len(MOTIFS)]


class FakeInstagram:
    def __init__(self, engine: Engine, clock: Clock) -> None:
        self.state = State(engine)
        self.clock = clock

    # --- test hooks -------------------------------------------------------
    def inject(self, fault: Fault | None) -> None:
        self.state.put("ig:fault", fault)

    def _check_token(self, token: str) -> None:
        known = token == TOKEN or token.startswith(TOKEN + ":")
        if self.state.get("ig:fault") == "token_expired" or not known:
            raise TokenExpiredError

    # --- account ----------------------------------------------------------
    def login_url(self, state: str, redirect_uri: str) -> str:
        """The practice login page of the app itself (routes/dev.py) stands in for Meta's."""
        return "/dev/instagram-login?" + urlencode({"state": state, "redirect_uri": redirect_uri})

    def exchange_code(self, code: str, redirect_uri: str) -> TokenBundle:
        if code in (NO_ACCOUNT, SEVERAL_ACCOUNTS):
            token = code  # get_account explains what is wrong with it
        elif code == "fake-code" or code.startswith("fake-code:"):
            token = TOKEN + code.removeprefix("fake-code")
        else:  # a code Meta would not know either
            raise UserFacingError(
                "instagram.exchange.what", "instagram.exchange.tried", "instagram.exchange.todo"
            )
        return TokenBundle(token, self.clock.now() + timedelta(days=60))

    def refresh_token(self, token: str) -> TokenBundle:
        self._check_token(token)
        return TokenBundle(token, self.clock.now() + timedelta(days=60))

    def get_account(self, token: str) -> Account:
        if token == NO_ACCOUNT:
            raise UserFacingError(
                "instagram.noaccount.what", "instagram.noaccount.tried", "instagram.noaccount.todo"
            )
        if token == SEVERAL_ACCOUNTS:
            raise UserFacingError(
                "instagram.several.what", "instagram.several.tried", "instagram.several.todo"
            )
        self._check_token(token)
        name = token.removeprefix(TOKEN).removeprefix(":").strip()[:30]
        picture = io.BytesIO()
        Image.new("RGB", (200, 200), "#c2410c").save(picture, "JPEG")
        return Account(
            f"fake-{name}" if name else "fake-account", name or "fake_shop", picture.getvalue()
        )

    # --- reading ----------------------------------------------------------
    def _all_media(self) -> list[MediaSummary]:
        published = [
            MediaSummary(v["id"], v["caption"], datetime.fromisoformat(v["at"]), "IMAGE")
            for _, v in self.state.items("ig:published:")
        ]
        base = self.clock.now().replace(hour=9, minute=0, second=0, microsecond=0)
        history = [
            MediaSummary(f"hist_{i}", f"Beitrag {i}", base - timedelta(days=2 * (i + 1)), kind)
            for i in range(HISTORY_SIZE)
            for kind, _ in [history_post(i)]
        ]
        return sorted(published + history, key=lambda m: m.timestamp, reverse=True)

    def list_media(self, token: str, after: str | None) -> MediaPage:
        self._check_token(token)
        media, start = self._all_media(), int(after or 0)
        end = start + PAGE_SIZE
        return MediaPage(media[start:end], str(end) if end < len(media) else None)

    def get_insights(self, token: str, media_id: str) -> InsightValues:
        self._check_token(token)
        if not media_id.startswith("hist_"):
            return InsightValues()  # freshly published: nothing measured yet
        i = int(media_id.removeprefix("hist_"))
        kind, motif = history_post(i)
        h = int(hashlib.sha256(f"ins{i}".encode()).hexdigest()[:8], 16)
        reach = int(1000 * MOTIF_EFFECT[motif] * (0.9 + (h % 20) / 100))
        return InsightValues(
            reach=reach,
            saved=reach // 20,
            shares=None if kind == "CAROUSEL" else reach // 40,  # missing stays None
            likes=reach // 10,
            comments=reach // 100,
            views=reach * 2 if kind == "REELS" else None,
            profile_visits=reach // 25,
            profile_activity=reach // 30,
            follows=reach // 200,
        )

    # --- publishing -------------------------------------------------------
    def create_container(self, token: str, req: ContainerRequest) -> str:
        self._check_token(token)
        cid = f"container_{uuid.uuid4().hex[:12]}"
        self.state.put(f"ig:container:{cid}", {"caption": req.caption, "urls": req.image_urls})
        return cid

    def get_container_status(self, token: str, container_id: str) -> ContainerStatus:
        self._check_token(token)
        if self.state.get(f"ig:container:{container_id}") is None:
            return ContainerStatus("EXPIRED")
        if self.state.get("ig:fault") == "container_error":
            return ContainerStatus("ERROR", "fake error")
        return ContainerStatus("FINISHED")

    def publish_container(self, token: str, container_id: str) -> str:
        self._check_token(token)
        c = self.state.get(f"ig:container:{container_id}")
        if c is None:
            raise KeyError(container_id)
        fault = self.state.get("ig:fault")
        if fault == "timeout_before_publish":
            raise TimeoutError("fake timeout before publish")
        media_id = f"media_{uuid.uuid4().hex[:12]}"
        self.state.add(
            "ig:published:",
            {"id": media_id, "caption": c["caption"], "at": self.clock.now().isoformat()},
        )
        if fault == "timeout_after_publish":  # the post exists, but the caller never hears of it
            raise TimeoutError("fake timeout after publish")
        return media_id

    def find_recent_media(self, token: str, since: datetime) -> list[MediaSummary]:
        self._check_token(token)
        return [m for m in self._all_media() if m.timestamp >= since]
