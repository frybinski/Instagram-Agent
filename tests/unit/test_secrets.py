import logging

import pytest
from cryptography.fernet import Fernet

from postloop.config import Settings
from postloop.domain.errors import UserFacingError
from postloop.secrets import SecretBox, install_log_redaction, redact

KEY = "sk-ant-api03-GEHEIM-abc_123"


def test_secret_round_trip_and_key_rotation() -> None:
    old, new = Fernet.generate_key().decode(), Fernet.generate_key().decode()
    stored = SecretBox(Settings(master_key=old)).encrypt(KEY)
    assert KEY not in stored
    rotated = SecretBox(Settings(master_key=f"{new},{old}"))  # new key first, old still reads
    assert rotated.decrypt(stored) == KEY
    with pytest.raises(UserFacingError):
        SecretBox(Settings(master_key=new)).decrypt(stored)  # without the old key: unreadable


def test_production_needs_a_master_key_development_does_not() -> None:
    assert SecretBox(Settings(app_env="development", master_key="")).encrypt(KEY) != KEY
    with pytest.raises(UserFacingError) as err:
        SecretBox(Settings(app_env="production", master_key="")).encrypt(KEY)
    assert err.value.what == "settings.nokey.what"


def test_secrets_are_masked_in_every_log_line(caplog: pytest.LogCaptureFixture) -> None:
    install_log_redaction()
    with caplog.at_level(logging.DEBUG):
        logging.getLogger("irgendein.modul").warning("key %s sent, x-api-key: %s", KEY, KEY)
        logging.getLogger("uvicorn.access").warning("GET /login/verify?token=aB-_9 HTTP/1.1")
    assert KEY not in caplog.text and "aB-_9" not in caplog.text and "***" in caplog.text
    assert redact("Bild kerze.jpg ist jetzt da") == "Bild kerze.jpg ist jetzt da"
