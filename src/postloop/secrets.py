"""Encryption of stored secrets (R5) and redaction of secrets in log lines."""

import base64
import hashlib
import logging
import re

from cryptography.fernet import Fernet, InvalidToken, MultiFernet

from postloop.config import Settings
from postloop.domain.errors import UserFacingError


class SecretBox:
    """MASTER_KEY holds one or more Fernet keys, comma separated: the first encrypts, all decrypt,
    so a key can be rotated without losing stored secrets."""

    def __init__(self, settings: Settings) -> None:
        keys = [k.strip() for k in settings.master_key.split(",") if k.strip()]
        if not keys and settings.app_env == "development":
            # Development only: derived from SECRET_KEY, so `make dev` works without setup.
            keys = [
                base64.urlsafe_b64encode(
                    hashlib.sha256(settings.secret_key.encode()).digest()
                ).decode()
            ]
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


# Things that must never reach a log line: provider keys, login-link secrets, and the value
# after a name that says it is a secret.
_SECRETS = re.compile(
    r"sk-ant-[\w-]+"
    r"|(?<=token=)[\w-]+"
    r"|(?i:(?<=x-api-key: )|(?<=api_key=)|(?<=authorization: bearer )|(?<=password=))\S+"
)


def redact(text: str) -> str:
    return _SECRETS.sub("***", text)


def install_log_redaction() -> None:
    """Every log record of the process passes through redact(), whoever writes it."""
    make = logging.getLogRecordFactory()
    if getattr(make, "redacts", False):
        return

    def record(*args: object, **kwargs: object) -> logging.LogRecord:
        r = make(*args, **kwargs)
        try:
            if r.name == "uvicorn.access" and isinstance(r.args, tuple) and r.args:
                # its formatter needs the arguments one by one; the request line is one of them
                r.args = tuple(redact(a) if isinstance(a, str) else a for a in r.args)
            else:
                r.msg, r.args = redact(r.getMessage()), None
        except Exception:  # noqa: S110  a log call with broken arguments stays as it is
            pass
        return r

    record.redacts = True  # type: ignore[attr-defined]
    logging.setLogRecordFactory(record)
