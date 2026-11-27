"""Calls the real Anthropic API. Costs a few cents. Runs only when asked for:

ANTHROPIC_API_KEY=... make test ARGS="-m live"
"""

import os
import uuid

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from postloop.adapters.models import gateway as gateway_module
from postloop.config import Settings
from postloop.learning.schema import SCHEMA
from postloop.models import Connection, Workspace
from postloop.ports.types import TagRequest
from postloop.secrets import SecretBox
from postloop.wiring import build_gateway
from tests.integration.conftest import _wipe, engine, picture  # noqa: F401  (fixture)

pytestmark = pytest.mark.live
KEY = os.environ.get("ANTHROPIC_API_KEY", "")


@pytest.mark.skipif(not KEY, reason="needs ANTHROPIC_API_KEY")
def test_real_key_tags_a_picture_and_the_cost_is_logged(engine: Engine) -> None:  # noqa: F811
    _wipe(engine)
    gateway_module._model_lists.clear()
    settings = Settings()
    gateway = build_gateway(settings, engine)
    assert gateway.check_key("anthropic", KEY).ok
    assert not gateway.check_key("anthropic", "sk-ant-api03-not-a-real-key").ok
    with Session(engine) as db, db.begin():
        ws = Workspace(name="Live")
        db.add(ws)
        db.flush()
        secret = SecretBox(settings).encrypt(KEY)
        db.add(
            Connection(
                workspace_id=ws.id, kind="anthropic", secret_encrypted=secret, secret_hint=""
            )
        )
        ws_id: uuid.UUID = ws.id
    data = picture("red", size=(1200, 900))
    result = gateway.tag_image(ws_id, TagRequest("0" * 64, lambda: data))
    assert result.motif in SCHEMA["motif"] and 0 <= result.confidence <= 1 and result.description
    with engine.connect() as c:
        tokens_in, tokens_out, cost, ok = c.execute(
            text("select input_tokens, output_tokens, cost_usd, ok from usage_log")
        ).one()
    assert ok and tokens_in > 0 and tokens_out > 0 and 0 < cost < 1
    _wipe(engine)
