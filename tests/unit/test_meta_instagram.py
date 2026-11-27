"""The real Instagram client against answers as Meta documents them (no network, respx).
Addresses, parameters and error codes: docs/api-notes/instagram-lesen.md."""

import logging
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
import respx

from postloop.adapters.instagram import GRAPH, MetaInstagram
from postloop.config import Settings
from postloop.domain.errors import TemporaryError, TokenExpiredError, UserFacingError
from postloop.secrets import install_log_redaction

NOW = datetime(2026, 11, 27, 12, tzinfo=UTC)
APP_SECRET = "a1b2C3D4e5F6g7H8"
USER_TOKEN = "EAAOcZDsecretTokenOfTheShop0123456789"
CODE = "AQBx-hBsH3-one-time-code"
BACK = "https://postloop.example/settings/instagram/callback"
ACCOUNTS = f"{GRAPH}/me/assigned_instagram_accounts"
EXPIRED = {"error": {"message": "Session has expired", "type": "OAuthException", "code": 190}}


class At:
    def now(self) -> datetime:
        return NOW


def client(**settings: str) -> MetaInstagram:
    values = {"meta_app_id": "990602627938098", "meta_app_secret": APP_SECRET}
    values |= {"meta_config_id": "1234567890"} | settings
    return MetaInstagram(Settings(fake_mode=False, **values), At())  # type: ignore[arg-type]


def test_is_not_built_in_fake_mode() -> None:
    with pytest.raises(RuntimeError, match="FAKE_MODE"):
        MetaInstagram(Settings(fake_mode=True), At())


def test_login_url_carries_the_configuration_and_no_secret() -> None:
    url = urlsplit(client().login_url("state-123", BACK))
    assert f"{url.scheme}://{url.netloc}{url.path}" == "https://www.facebook.com/dialog/oauth"
    assert parse_qs(url.query) == {
        "client_id": ["990602627938098"],
        "config_id": ["1234567890"],
        "redirect_uri": [BACK],
        "response_type": ["code"],
        "state": ["state-123"],
        "prompt": ["login"],
    }
    assert APP_SECRET not in url.query


def test_login_url_explains_a_server_that_is_not_set_up() -> None:
    with pytest.raises(UserFacingError) as err:
        client(meta_config_id="").login_url("s", BACK)
    assert err.value.what == "instagram.setup.what" and err.value.status == 503


@respx.mock
def test_exchange_code() -> None:
    route = respx.get(f"{GRAPH}/oauth/access_token").respond(
        json={"access_token": USER_TOKEN, "token_type": "bearer", "expires_in": 5183944}
    )
    bundle = client().exchange_code(CODE, BACK)
    assert bundle.access_token == USER_TOKEN
    assert bundle.expires_at == NOW + timedelta(seconds=5183944)
    assert dict(route.calls.last.request.url.params) == {
        "client_id": "990602627938098",
        "client_secret": APP_SECRET,
        "redirect_uri": BACK,
        "code": CODE,
    }


@respx.mock
@pytest.mark.parametrize("extra", [{}, {"expires_in": 0}])
def test_token_without_an_end_does_not_expire(extra: dict[str, int]) -> None:
    respx.get(f"{GRAPH}/oauth/access_token").respond(json={"access_token": USER_TOKEN} | extra)
    assert client().exchange_code(CODE, BACK).expires_at is None


@respx.mock
@pytest.mark.parametrize(
    "answer",
    [
        {"error": {"message": "This authorization code has been used.", "type": "OAuthException"}},
        {"token_type": "bearer"},
    ],
)
def test_refused_code_is_explained(answer: dict[str, object]) -> None:
    respx.get(f"{GRAPH}/oauth/access_token").respond(400 if "error" in answer else 200, json=answer)
    with pytest.raises(UserFacingError) as err:
        client().exchange_code(CODE, BACK)
    assert err.value.what == "instagram.exchange.what"


@respx.mock
def test_get_account_with_picture() -> None:
    accounts = respx.get(ACCOUNTS).respond(
        json={"data": [{"id": "17841405822304914", "username": "blumenladen"}], "paging": {}}
    )
    respx.get(f"{GRAPH}/17841405822304914").respond(
        json={"profile_picture_url": "https://scontent.example/p.jpg", "id": "17841405822304914"}
    )
    picture = respx.get("https://scontent.example/p.jpg").respond(content=b"jpeg-bytes")
    account = client().get_account(USER_TOKEN)
    assert (account.id, account.username, account.picture) == (
        "17841405822304914",
        "blumenladen",
        b"jpeg-bytes",
    )
    assert dict(accounts.calls.last.request.url.params) == {
        "fields": "id,username",
        "access_token": USER_TOKEN,
    }
    assert USER_TOKEN not in str(picture.calls.last.request.url)  # the file host gets no token


@respx.mock
@pytest.mark.parametrize(
    "picture_answer",
    [
        httpx.Response(200, json=EXPIRED),
        httpx.Response(200, json={"profile_picture_url": "http://plain.example/p.jpg"}),
        httpx.Response(200, json={"id": "1"}),
    ],
)
def test_account_without_a_readable_picture_still_connects(picture_answer: httpx.Response) -> None:
    respx.get(ACCOUNTS).respond(json={"data": [{"id": "1", "username": "laden"}]})
    respx.get(f"{GRAPH}/1").mock(return_value=picture_answer)
    assert client().get_account(USER_TOKEN).picture is None


@respx.mock
def test_picture_that_cannot_be_fetched_or_is_too_large_is_left_out() -> None:
    respx.get(ACCOUNTS).respond(json={"data": [{"id": "1", "username": "laden"}]})
    respx.get(f"{GRAPH}/1").respond(json={"profile_picture_url": "https://scontent.example/p"})
    file = respx.get("https://scontent.example/p")
    for answer in (httpx.Response(404), httpx.Response(200, content=b"x" * (2 * 1024 * 1024 + 1))):
        file.mock(return_value=answer)
        assert client().get_account(USER_TOKEN).picture is None
    file.mock(side_effect=httpx.ConnectTimeout("no route"))
    assert client().get_account(USER_TOKEN).picture is None


@respx.mock
@pytest.mark.parametrize(
    ("accounts", "explanation"),
    [
        ([], "instagram.noaccount.what"),
        ([{"id": "1", "username": "a"}, {"id": "2", "username": "b"}], "instagram.several.what"),
        ([{"id": "../me", "username": "odd"}], "instagram.noaccount.what"),  # never into a path
    ],
)
def test_not_exactly_one_account_is_explained(
    accounts: list[dict[str, str]], explanation: str
) -> None:
    respx.get(ACCOUNTS).respond(json={"data": accounts})
    with pytest.raises(UserFacingError) as err:
        client().get_account(USER_TOKEN)
    assert err.value.what == explanation


@respx.mock
def test_check_keeps_a_working_token() -> None:
    respx.get(ACCOUNTS).respond(json={"data": [{"id": "1", "username": "laden"}]})
    bundle = client().refresh_token(USER_TOKEN)
    assert (bundle.access_token, bundle.expires_at) == (USER_TOKEN, None)


@respx.mock
@pytest.mark.parametrize(
    "answer",
    [
        httpx.Response(400, json=EXPIRED),
        httpx.Response(400, json={"error": {"type": "OAuthException", "code": 10}}),
        httpx.Response(403, json={"error": {"type": "GraphMethodException", "code": 200}}),
        httpx.Response(200, json={"data": []}),  # the account is no longer shared with the app
    ],
)
def test_check_asks_to_connect_again(answer: httpx.Response) -> None:
    respx.get(ACCOUNTS).mock(return_value=answer)
    with pytest.raises(TokenExpiredError):
        client().refresh_token(USER_TOKEN)


@respx.mock
@pytest.mark.parametrize(
    "answer",
    [
        httpx.Response(400, json={"error": {"type": "OAuthException", "code": 80002}}),
        httpx.Response(400, json={"error": {"type": "OAuthException", "code": 4}}),
        httpx.Response(500, json={"error": {"code": 2, "message": "Service temporarily down"}}),
        httpx.Response(502, text="<html>Bad Gateway</html>"),
    ],
)
def test_outage_and_call_limit_are_worth_another_try(answer: httpx.Response) -> None:
    respx.get(ACCOUNTS).mock(return_value=answer)
    with pytest.raises(TemporaryError) as err:
        client().refresh_token(USER_TOKEN)
    assert err.value.what == "instagram.unreachable.what"


@respx.mock
def test_no_connection_is_worth_another_try_and_hides_the_address() -> None:
    respx.get(ACCOUNTS).mock(side_effect=httpx.ConnectError("boom"))
    with pytest.raises(TemporaryError) as err:
        client().refresh_token(USER_TOKEN)
    assert err.value.__cause__ is None and err.value.__suppress_context__  # no address in a trace
    assert USER_TOKEN not in err.value.details


@respx.mock
def test_other_refusals_are_shown_without_secrets() -> None:
    message = f"Unsupported get request with access_token={USER_TOKEN}"
    respx.get(ACCOUNTS).respond(
        400, json={"error": {"message": message, "type": "GraphMethodException", "code": 100}}
    )
    with pytest.raises(UserFacingError) as err:
        client().refresh_token(USER_TOKEN)
    assert not isinstance(err.value, TemporaryError)
    assert err.value.what == "instagram.failed.what" and "Meta 100" in err.value.details
    assert USER_TOKEN not in err.value.details


@respx.mock
def test_secrets_never_reach_the_log(caplog: pytest.LogCaptureFixture) -> None:
    install_log_redaction()
    respx.get(f"{GRAPH}/oauth/access_token").respond(json={"access_token": USER_TOKEN})
    respx.get(ACCOUNTS).respond(json={"data": [{"id": "1", "username": "laden"}]})
    respx.get(f"{GRAPH}/1").respond(json={})
    with caplog.at_level(logging.DEBUG):
        meta = client()
        meta.get_account(meta.exchange_code(CODE, BACK).access_token)
    assert "oauth/access_token" in caplog.text  # the HTTP library did log the requests
    for secret in (USER_TOKEN, APP_SECRET, CODE):
        assert secret not in caplog.text
