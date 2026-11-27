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


@pytest.mark.parametrize("env", ["development", "production"])
def test_without_a_master_key_nothing_is_saved_in_any_mode(env: str) -> None:
    # no built-in or derived key: it would be the same on every server and publicly known
    with pytest.raises(UserFacingError) as err:
        SecretBox(Settings(app_env=env, master_key="")).encrypt(KEY)
    assert err.value.what == "settings.nokey.what"


def test_secrets_are_masked_in_every_log_line(caplog: pytest.LogCaptureFixture) -> None:
    install_log_redaction()
    with caplog.at_level(logging.DEBUG):
        logging.getLogger("irgendein.modul").warning("key %s sent, x-api-key: %s", KEY, KEY)
        logging.getLogger("uvicorn.access").warning("GET /login/verify?token=aB-_9 HTTP/1.1")
    assert KEY not in caplog.text and "aB-_9" not in caplog.text and "***" in caplog.text
    assert redact("Bild kerze.jpg ist jetzt da") == "Bild kerze.jpg ist jetzt da"


@pytest.mark.parametrize(
    "line",
    [
        "headers={'x-api-key': 'GEHEIM123', 'accept': 'x'}",
        "{'authorization': 'Bearer GEHEIM123'}",
        '{"api_key": "GEHEIM123"}',
        "Authorization: Bearer GEHEIM123",
        "secret=GEHEIM123&next=1",
        "MASTER_KEY=GEHEIM123",
        "GET /login/verify?token=GEHEIM123 HTTP/1.1",
        "key sk-proj-GEHEIM123456789 and AIzaGEHEIM1234567890123456",
        "token of a shop at Meta: EAAGEHEIM0123456789abcdef",
        "GET /settings/instagram/callback?code=GEHEIM123&state=abc HTTP/1.1",
        "GET https://graph.facebook.com/v27.0/oauth/access_token?client_id=1&code=GEHEIM123",
    ],
)
def test_secrets_are_masked_in_the_shapes_they_usually_take(line: str) -> None:
    assert "GEHEIM" not in redact(line) and "***" in redact(line)


def test_server_start_lines_keep_their_arguments() -> None:
    install_log_redaction()  # uvicorn's formatters read the arguments one by one
    make = logging.getLogRecordFactory()
    record = make("uvicorn.error", logging.INFO, __file__, 1, "Started process [%d]", (4711,), None)
    assert record.args == (4711,) and record.getMessage() == "Started process [4711]"
    line = make("uvicorn.access", logging.INFO, __file__, 1, '%s - "%s"', ("1.2.3.4", KEY), None)
    assert line.getMessage() == '1.2.3.4 - "***"'


def test_ordinary_codes_stay_readable() -> None:
    # only the one-time code in an address is hidden, not every number called "code"
    assert redact("status_code=200, error code=190") == "status_code=200, error code=190"
