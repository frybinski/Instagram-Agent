"""Encryption of stored secrets (R5) and redaction of secrets in log lines."""

import logging
import re

from cryptography.fernet import Fernet, InvalidToken, MultiFernet

from postloop.config import Settings
from postloop.domain.errors import UserFacingError


class SecretBox:
    """MASTER_KEY holds one or more Fernet keys, comma separated: the first encrypts, all decrypt,
    so a key can be rotated without losing stored secrets."""

    def __init__(self, settings: Settings) -> None:
        # No fallback on purpose: a key derived from a default value would be publicly known.
        keys = [k.strip() for k in settings.master_key.split(",") if k.strip()]
        self.fernet = MultiFernet([Fernet(k) for k in keys]) if keys else None

    def _ready(self) -> MultiFernet:
        if self.fernet is None:
            raise UserFacingError(
                "settings.nokey.what", "settings.nokey.tried", "settings.nokey.todo", status=503
            )
        return self.fernet

    def encrypt(self, secret: str) -> str:
        return self._ready().encrypt(secret.encode()).decode()

    def decrypt(self, stored: str) -> str:
        try:
            return self._ready().decrypt(stored.encode()).decode()
        except InvalidToken:
            raise UserFacingError(
                "settings.nokey.what", "settings.nokey.tried", "settings.nokey.todo", status=503
            ) from None


# Things that must never reach a log line: provider keys by their shape, and whatever follows a
# name that says it is a secret (as text, header, query string or dict/JSON entry).
_KEYS = re.compile(
    r"sk-[A-Za-z0-9_-]{12,}|AIza[A-Za-z0-9_-]{20,}|EAA[A-Za-z0-9]{16,}"
)  # last: Meta
_NAMED = re.compile(
    r"""(?i)((?:x-api-key|api[_-]?key|authorization|secret|password|master_key|token)"""
    r"""["']?\s*[:=]\s*["']?(?:bearer\s+)?)([^\s"',}&]+)"""
)


# The one-time code Meta hands back in the address of the return page.
_CODE = re.compile(r"([?&]code=)[^&\s\"']+")


def redact(text: str) -> str:
    """shortcut: knows shapes and names, not values. Tracebacks and `extra` fields of a log
    record do not pass through it; add the shape of each new provider's keys above."""
    return _CODE.sub(r"\1***", _NAMED.sub(r"\1***", _KEYS.sub("***", text)))


def install_log_redaction() -> None:
    """Every log record of the process passes through redact(), whoever writes it."""
    make = logging.getLogRecordFactory()
    if getattr(make, "redacts", False):
        return

    def record(*args: object, **kwargs: object) -> logging.LogRecord:
        r = make(*args, **kwargs)
        try:
            if r.name.startswith("uvicorn") and isinstance(r.args, tuple) and r.args:
                # its formatters need the arguments one by one; the request line is one of them
                r.args = tuple(redact(a) if isinstance(a, str) else a for a in r.args)
            else:
                r.msg, r.args = redact(r.getMessage()), None
        except Exception:  # noqa: S110  a log call with broken arguments stays as it is
            pass
        return r

    record.redacts = True  # type: ignore[attr-defined]
    logging.setLogRecordFactory(record)
