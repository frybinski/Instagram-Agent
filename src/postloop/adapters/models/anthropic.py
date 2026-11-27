"""Anthropic as a model provider. Request and response shapes: docs/api-notes/anthropic.md.
Only the gateway in this package may use it (R15)."""

import base64
import json
from dataclasses import dataclass
from typing import Any

import anthropic

from postloop.domain.errors import TemporaryError, UserFacingError

FAMILY = "claude"
MAX_OUTPUT_TOKENS = 4000  # thinking counts as output and cannot be switched off on Opus 5.5
MAX_INPUT_TOKENS = 3000  # a 1024 px picture is at most 1369 tokens, plus prompt and schema


@dataclass(frozen=True)
class Answer:
    data: dict[str, Any] | None  # None: no usable answer (refused, cut off, not JSON)
    model: str
    input_tokens: int
    output_tokens: int


def _error(exc: anthropic.APIError) -> UserFacingError:
    """Provider errors in the user's words. The details never contain the key."""
    status = getattr(exc, "status_code", None)
    details = (
        f"{type(exc).__name__} {status or ''} {getattr(exc, 'request_id', None) or ''}".strip()
    )
    kind, cls = "rejected", UserFacingError
    if isinstance(exc, anthropic.AuthenticationError | anthropic.PermissionDeniedError):
        kind = "key"
    elif isinstance(exc, anthropic.EnforcedSpendLimitReachedError) or status == 402:
        kind = "credit"
    elif isinstance(exc, anthropic.APIConnectionError | anthropic.RateLimitError) or (
        status is not None and status >= 500
    ):
        kind, cls = "unreachable", TemporaryError
    texts = {
        "key": ("provider.key.what", "provider.key.tried", "provider.key.todo"),
        "credit": ("provider.credit.what", "provider.credit.tried", "provider.credit.todo"),
        "unreachable": (
            "provider.unreachable.what",
            "provider.unreachable.tried",
            "provider.unreachable.todo",
        ),
        "rejected": ("provider.rejected.what", "provider.rejected.tried", "provider.rejected.todo"),
    }[kind]
    return cls(*texts, details=details, status=502)


class AnthropicProvider:
    def __init__(self, api_key: str, http_client: anthropic.DefaultHttpxClient | None = None):
        # The address is fixed on purpose: an ANTHROPIC_BASE_URL in the server's environment must
        # not send the users' keys anywhere else.
        self.client = anthropic.Anthropic(
            api_key=api_key, base_url="https://api.anthropic.com", http_client=http_client
        )

    def list_models(self) -> list[str]:
        """Free of charge; also the cheapest way to find out whether a key works."""
        try:
            return [m.id for m in self.client.models.list()]
        except anthropic.APIError as exc:
            raise _error(exc) from None

    def tag(self, model: str, jpeg: bytes, prompt: str, schema: dict[str, Any]) -> Answer:
        try:
            r = self.client.messages.create(
                model=model,
                max_tokens=MAX_OUTPUT_TOKENS,
                system=prompt,
                output_config={
                    "effort": "low",
                    "format": {"type": "json_schema", "schema": schema},
                },
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image",
                                "source": {
                                    "type": "base64",
                                    "media_type": "image/jpeg",
                                    "data": base64.standard_b64encode(jpeg).decode(),
                                },
                            },
                            {"type": "text", "text": "Ordne dieses Foto ein."},
                        ],
                    }
                ],
            )
        except anthropic.APIError as exc:
            raise _error(exc) from None
        data = None
        if r.stop_reason == "end_turn":  # refusal and max_tokens may break the schema
            try:
                data = json.loads(next(b.text for b in r.content if b.type == "text"))
            except (StopIteration, ValueError):
                pass
        return Answer(
            data if isinstance(data, dict) else None,
            r.model,
            r.usage.input_tokens,
            r.usage.output_tokens,
        )
