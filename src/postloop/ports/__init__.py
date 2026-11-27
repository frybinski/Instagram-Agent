from datetime import datetime, timedelta
from typing import Protocol

from postloop.ports.types import (
    Account,
    CaptionDraft,
    ContainerRequest,
    ContainerStatus,
    InsightValues,
    JudgeRequest,
    JudgeVerdict,
    KeyCheck,
    MediaPage,
    MediaSummary,
    ModelInfo,
    Provider,
    SourceFile,
    SourceRef,
    TagRequest,
    TagResult,
    TokenBundle,
    WorkspaceId,
    WriteRequest,
)

SIGNED_LINK_TTL = timedelta(minutes=10)  # default lifetime of a link to a stored file


class Clock(Protocol):
    def now(self) -> datetime: ...  # always UTC, timezone-aware


class Storage(Protocol):
    def put(self, key: str, data: bytes, content_type: str) -> None: ...
    def get(self, key: str) -> bytes: ...  # KeyError if missing
    def delete(self, key: str) -> None: ...  # no error if missing
    def signed_url(self, key: str, expires_in: timedelta) -> str: ...


class Mailer(Protocol):
    def send(self, to: str, subject: str, text: str, html: str | None = None) -> None: ...


class MediaSource(Protocol):
    def fetch(self, ref: SourceRef) -> SourceFile: ...  # KeyError if unknown


class InstagramClient(Protocol):
    def login_url(self, state: str, redirect_uri: str) -> str: ...  # Meta's login page
    def exchange_code(self, code: str, redirect_uri: str) -> TokenBundle: ...
    # Checks token and account; TokenExpiredError when the user has to connect again.
    def refresh_token(self, token: str) -> TokenBundle: ...
    def get_account(self, token: str) -> Account: ...
    def list_media(self, token: str, after: str | None) -> MediaPage: ...
    def get_insights(self, token: str, media_id: str) -> InsightValues: ...
    def create_container(self, token: str, req: ContainerRequest) -> str: ...
    def get_container_status(self, token: str, container_id: str) -> ContainerStatus: ...
    def publish_container(self, token: str, container_id: str) -> str: ...
    def find_recent_media(self, token: str, since: datetime) -> list[MediaSummary]: ...


class ModelGateway(Protocol):
    def tag_image(self, ws: WorkspaceId, req: TagRequest) -> TagResult: ...
    def write_caption(self, ws: WorkspaceId, req: WriteRequest) -> CaptionDraft: ...
    def judge_caption(self, ws: WorkspaceId, req: JudgeRequest) -> JudgeVerdict: ...
    def list_models(self, ws: WorkspaceId, provider: Provider) -> list[ModelInfo]: ...
    def check_key(self, provider: Provider, secret: str) -> KeyCheck: ...
