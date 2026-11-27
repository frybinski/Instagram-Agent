"""The real gateway and the Anthropic adapter against answers shaped as the official documentation
describes them (docs/api-notes/anthropic.md). No network: the SDK gets a transport that answers."""

import base64
import io
import json
import uuid
from collections.abc import Callable, Iterator
from decimal import Decimal

import anthropic
import httpx2
import pytest
from PIL import Image
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from postloop.adapters.fake.basics import FakeClock
from postloop.adapters.models import gateway as gateway_module
from postloop.adapters.models.anthropic import AnthropicProvider
from postloop.adapters.models.gateway import Gateway
from postloop.config import Settings
from postloop.domain.errors import TemporaryError, UserFacingError
from postloop.models import Connection, Workspace
from postloop.ports.types import TagRequest
from postloop.secrets import SecretBox
from tests.integration.conftest import _wipe, picture

KEY = "sk-ant-api03-TEST-KEY-for-the-gateway-9Zq7"
Handler = Callable[[httpx2.Request], httpx2.Response]


def models_page(*ids: str) -> httpx2.Response:
    data = [
        {"type": "model", "id": i, "display_name": i, "created_at": "2026-01-01T00:00:00Z"}
        for i in ids
    ]  # noqa: E501
    return httpx2.Response(
        200, json={"data": data, "has_more": False, "first_id": ids[0], "last_id": ids[-1]}
    )  # noqa: E501


def message(answer: object, stop_reason: str = "end_turn") -> httpx2.Response:
    body = answer if isinstance(answer, str) else json.dumps(answer)
    return httpx2.Response(
        200,
        json={
            "id": "msg_01XFDUDYJgAACzvnptvVoYEL",
            "type": "message",
            "role": "assistant",
            "model": "claude-opus-5-5",
            "content": [{"type": "text", "text": body}],
            "stop_reason": stop_reason,
            "stop_sequence": None,
            "usage": {"input_tokens": 1400, "output_tokens": 60},
        },
    )


def error(status: int, kind: str, **extra: object) -> httpx2.Response:
    body = {
        "type": "error",
        "error": {"type": kind, "message": "x", **extra},
        "request_id": "req_1",
    }
    return httpx2.Response(status, json=body, headers={"x-should-retry": "false"})


GOOD = {"motif": "person", "confidence": 0.9, "description": "Eine Person hält eine Kerze."}


class Anthropic:
    """Stands in for api.anthropic.com: answers /v1/models itself, /v1/messages from a queue."""

    def __init__(
        self, *answers: httpx2.Response | Exception, models: tuple[str, ...] = ("claude-opus-5-5",)
    ):
        self.answers, self.models, self.requests = list(answers), models, []  # type: ignore[var-annotated]
        self.list_calls = 0

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        if request.url.path == "/v1/models":
            self.list_calls += 1
            return models_page(*self.models)
        self.requests.append(request)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    def provider(self, key: str) -> AnthropicProvider:
        client = anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(self))
        return AnthropicProvider(key, http_client=client)


@pytest.fixture
def ws(engine: Engine) -> Iterator[uuid.UUID]:
    """A workspace with a stored (encrypted) Anthropic key."""
    _wipe(engine)
    gateway_module._model_lists.clear()
    with Session(engine) as db, db.begin():
        w = Workspace(name="Laden")
        db.add(w)
        db.flush()
        secret = SecretBox(Settings()).encrypt(KEY)
        db.add(
            Connection(
                workspace_id=w.id, kind="anthropic", secret_encrypted=secret, secret_hint="9Zq7"
            )
        )  # noqa: E501
        ws_id = w.id
    yield ws_id
    _wipe(engine)


def gateway(engine: Engine, api: Anthropic) -> Gateway:
    return Gateway(engine, FakeClock(engine), SecretBox(Settings()), {"anthropic": api.provider})


def request(data: bytes | None = None) -> TagRequest:
    data = data or picture(size=(3000, 2000))
    return TagRequest("a" * 64, lambda: data)


def usage(engine: Engine) -> list[tuple[object, ...]]:
    with engine.connect() as c:
        q = (
            "select model, input_tokens, output_tokens, cost_usd, ok "
            "from usage_log order by created_at"
        )
        return [tuple(r) for r in c.execute(text(q))]


def test_tagging_sends_a_small_picture_and_logs_the_cost(engine: Engine, ws: uuid.UUID) -> None:
    api = Anthropic(message(GOOD))
    result = gateway(engine, api).tag_image(ws, request())
    assert (result.motif, result.confidence) == ("person", 0.9) and "Kerze" in result.description
    (sent,) = api.requests
    body = json.loads(sent.content)
    assert KEY in sent.headers["authorization"]  # the stored key, decrypted only for the call
    assert sent.url.host == "api.anthropic.com"
    assert body["model"] == "claude-opus-5-5" and body["output_config"]["effort"] == "low"
    schema = body["output_config"]["format"]["schema"]
    assert "product_cutout" in schema["properties"]["motif"]["enum"]
    assert schema["additionalProperties"] is False and "Produktfoto" in body["system"]
    image = body["messages"][0]["content"][0]["source"]
    assert image["media_type"] == "image/jpeg"
    assert Image.open(io.BytesIO(base64.b64decode(image["data"]))).size == (1024, 683)
    # 1400 input tokens at 4 $ and 60 output tokens at 20 $ per million
    assert usage(engine) == [("claude-opus-5-5", 1400, 60, Decimal("0.006800"), True)]


def test_monthly_limit_reached_means_no_call(engine: Engine, ws: uuid.UUID) -> None:
    def spent(amount: str, when: str = "now()") -> None:
        with engine.begin() as c:
            c.execute(text("delete from usage_log"))
            c.execute(
                text(
                    "insert into usage_log (id, workspace_id, created_at, role, provider, model,"
                    " prompt_version, cost_usd, ok, detail) values (gen_random_uuid(), :ws,"
                    f" {when}, 'tagger', 'anthropic', 'm', 'v', :amount, true, '')"
                ),
                {"ws": ws, "amount": amount},
            )

    api = Anthropic(message(GOOD), message(GOOD))
    spent("9.95")  # limit 10 $; one more call could cost up to 0.092 $
    with pytest.raises(UserFacingError) as err:
        gateway(engine, api).tag_image(ws, request())
    assert err.value.what == "budget.what" and api.requests == []
    spent("9.95", "now() - interval '40 days'")  # last month does not count
    gateway(engine, api).tag_image(ws, request())
    spent("9.905")  # room for exactly one more call
    gateway(engine, api).tag_image(ws, request())
    with pytest.raises(UserFacingError):  # that call's 0.0068 $ now counts
        gateway(engine, Anthropic(message(GOOD))).tag_image(ws, request())
    assert len(api.requests) == 2


@pytest.mark.parametrize(
    "bad",
    [
        message({**GOOD, "motif": "quatsch"}),
        message({**GOOD, "confidence": 7}),
        message("kein json"),
        message(GOOD, stop_reason="refusal"),
        message(GOOD, stop_reason="max_tokens"),
    ],
)
def test_unusable_answer_is_asked_again_once(
    engine: Engine, ws: uuid.UUID, bad: httpx2.Response
) -> None:
    api = Anthropic(bad, message(GOOD))
    assert gateway(engine, api).tag_image(ws, request()).motif == "person"
    assert [row[4] for row in usage(engine)] == [False, True]  # both calls cost and are logged
    api = Anthropic(bad, bad, message(GOOD))
    with pytest.raises(UserFacingError) as err:
        gateway(engine, api).tag_image(ws, request())
    assert err.value.what == "ai.answer.what" and len(api.requests) == 2  # never a third call


@pytest.mark.parametrize(
    ("answer", "what", "temporary"),
    [
        (error(401, "authentication_error"), "provider.key.what", False),
        (error(403, "permission_error"), "provider.key.what", False),
        (error(402, "billing_error"), "provider.credit.what", False),
        (
            error(429, "rate_limit_error", details={"error_code": "enforced_spend_limit_reached"}),
            "provider.credit.what",
            False,
        ),
        (
            error(429, "rate_limit_error", details={"error_code": "contract_spend_limit_reached"}),
            "provider.credit.what",
            False,
        ),
        (error(429, "rate_limit_error"), "provider.unreachable.what", True),
        (error(529, "overloaded_error"), "provider.unreachable.what", True),
        (error(400, "invalid_request_error"), "provider.rejected.what", False),
    ],
)
def test_provider_errors_become_understandable_messages(
    engine: Engine, ws: uuid.UUID, answer: httpx2.Response, what: str, temporary: bool
) -> None:
    with pytest.raises(UserFacingError) as err:
        gateway(engine, Anthropic(answer)).tag_image(ws, request())
    assert err.value.what == what and isinstance(err.value, TemporaryError) == temporary
    assert KEY not in err.value.details
    assert usage(engine) == [
        ("claude-opus-5-5", None, None, Decimal("0"), False)
    ]  # no made-up numbers


def test_why_nothing_can_be_called_is_said_precisely(engine: Engine, ws: uuid.UUID) -> None:
    def refused(api: Anthropic) -> str:
        gateway_module._model_lists.clear()
        with pytest.raises(UserFacingError) as err:
            gateway(engine, api).tag_image(ws, request())
        assert api.requests == []  # in none of these cases a request goes out
        return err.value.what

    # the key works, but the provider does not offer the model of the preset
    assert refused(Anthropic(message(GOOD), models=("claude-other",))) == "ai.unavailable.what"
    with engine.begin() as c:
        c.execute(text("update connection set status = 'invalid'"))
    assert refused(Anthropic(message(GOOD))) == "provider.key.what"  # stored key stopped working
    with engine.begin() as c:
        c.execute(text("delete from connection"))
    assert refused(Anthropic(message(GOOD))) == "ai.missing.what"  # no key at all


def test_no_answer_is_one_request_with_unknown_cost_that_counts_fully(
    engine: Engine, ws: uuid.UUID
) -> None:
    timeout = httpx2.ReadTimeout("no answer in time")
    api = Anthropic(timeout, message(GOOD))
    with pytest.raises(TemporaryError):
        gateway(engine, api).tag_image(ws, request())
    assert len(api.requests) == 1  # no hidden repeats: each could be charged
    assert usage(engine) == [("claude-opus-5-5", None, None, None, False)]  # unknown stays empty
    with engine.begin() as c:  # 9.90 $ known + one call of unknown cost (up to 0.092 $) + next call
        c.execute(
            text(
                "insert into usage_log (id, workspace_id, created_at, role, provider, model,"
                " prompt_version, cost_usd, ok, detail) select gen_random_uuid(), id, now(),"
                " 'tagger', 'anthropic', 'm', 'v', 9.90, true, '' from workspace"
            )
        )
    with pytest.raises(UserFacingError) as err:
        gateway(engine, api).tag_image(ws, request())
    assert err.value.what == "budget.what" and len(api.requests) == 1


def test_never_connected_costs_nothing(engine: Engine, ws: uuid.UUID) -> None:
    api = Anthropic(httpx2.ConnectError("network down"))
    with pytest.raises(TemporaryError):
        gateway(engine, api).tag_image(ws, request())
    assert usage(engine) == [("claude-opus-5-5", None, None, Decimal("0"), False)]


def test_model_list_is_read_again_when_the_key_changes(engine: Engine, ws: uuid.UUID) -> None:
    api = Anthropic(message(GOOD), message(GOOD), message(GOOD))
    g = gateway(engine, api)
    g.tag_image(ws, request())
    g.tag_image(ws, request())
    assert api.list_calls == 1  # within the hour: one list for the same key
    with engine.begin() as c:
        new = SecretBox(Settings()).encrypt("sk-ant-api03-another-key-0000")
        c.execute(text("update connection set secret_encrypted = :s"), {"s": new})
    g.tag_image(ws, request())
    assert api.list_calls == 2 and "another-key" in api.requests[-1].headers["authorization"]


def test_server_wide_custom_headers_are_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_CUSTOM_HEADERS", "Authorization: Bearer operator-token")
    with pytest.raises(RuntimeError, match="ANTHROPIC_CUSTOM_HEADERS"):
        AnthropicProvider(KEY)  # they would be sent instead of the user's key


def test_key_check_and_model_list(engine: Engine, ws: uuid.UUID) -> None:
    g = gateway(engine, Anthropic())
    assert g.check_key("anthropic", KEY).ok
    assert [m.id for m in g.list_models(ws, "anthropic")] == ["claude-opus-5-5"]

    def refuse(request: httpx2.Request) -> httpx2.Response:
        return error(401, "authentication_error")

    def down(request: httpx2.Request) -> httpx2.Response:
        return error(529, "overloaded_error")

    def with_api(handler: Handler) -> Gateway:
        client = anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(handler))
        factory = {"anthropic": lambda key: AnthropicProvider(key, http_client=client)}
        return Gateway(engine, FakeClock(engine), SecretBox(Settings()), factory)

    assert not with_api(refuse).check_key("anthropic", "sk-ant-falsch").ok
    with pytest.raises(TemporaryError):  # a provider that is down says nothing about the key
        with_api(down).check_key("anthropic", KEY)
