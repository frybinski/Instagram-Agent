from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal
from uuid import UUID

WorkspaceId = UUID
Provider = Literal["openrouter", "anthropic", "openai", "google"]
MediaType = Literal["IMAGE", "CAROUSEL", "REELS"]
ContainerState = Literal["IN_PROGRESS", "FINISHED", "ERROR", "EXPIRED"]


@dataclass(frozen=True)
class SourceRef:
    kind: str  # "upload", "drive", ...
    ref: str


@dataclass(frozen=True)
class SourceFile:
    data: bytes
    filename: str
    origin: str


@dataclass(frozen=True)
class Mail:
    to: str
    subject: str
    text: str
    html: str | None = None


@dataclass(frozen=True)
class TokenBundle:
    access_token: str
    expires_at: datetime | None  # None: does not expire (ADR 0005)


@dataclass(frozen=True)
class Account:
    id: str
    username: str
    picture: bytes | None = None  # profile picture as delivered, if there is one


@dataclass(frozen=True)
class MediaSummary:
    id: str
    caption: str
    timestamp: datetime
    media_type: MediaType


@dataclass(frozen=True)
class MediaPage:
    items: list[MediaSummary]
    next_cursor: str | None


@dataclass(frozen=True)
class InsightValues:
    """A missing value stays None, never 0 (R6)."""

    reach: int | None = None
    saved: int | None = None
    shares: int | None = None
    likes: int | None = None
    comments: int | None = None
    views: int | None = None
    profile_visits: int | None = None
    profile_activity: int | None = None
    follows: int | None = None


@dataclass(frozen=True)
class ContainerRequest:
    image_urls: list[str]
    caption: str
    alt_text: str = ""


@dataclass(frozen=True)
class ContainerStatus:
    state: ContainerState
    detail: str = ""


@dataclass(frozen=True)
class TagRequest:
    image_sha256: str
    load: Callable[[], bytes]  # the JPEG; called only by gateways that really look at the picture


@dataclass(frozen=True)
class TagResult:
    motif: str  # a value of SCHEMA["motif"]
    confidence: float  # 0 to 1
    description: str  # one or two factual sentences, the base for captions and alt text


@dataclass(frozen=True)
class WriteRequest:
    brief: str
    brand_rules: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class CaptionDraft:
    text: str
    hashtags: list[str]
    alt_text: str


@dataclass(frozen=True)
class JudgeRequest:
    text: str


@dataclass(frozen=True)
class JudgeVerdict:
    scores: dict[str, int]
    critique: str


@dataclass(frozen=True)
class ModelInfo:
    id: str
    provider: Provider
    family: str


@dataclass(frozen=True)
class KeyCheck:
    ok: bool
    detail: str = ""
