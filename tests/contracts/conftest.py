"""Contract suites run against every implementation of a port. Real adapters add themselves to the
`params` lists below when they exist."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from moto import mock_aws
from sqlalchemy import Engine

from postloop.adapters.fake.basics import (
    START,
    FakeClock,
    FakeMailer,
    FakeMediaSource,
    FakeStorage,
)
from postloop.adapters.fake.instagram import FakeInstagram
from postloop.adapters.fake.models import FakeModelGateway
from postloop.adapters.fake.state import State
from postloop.adapters.storage_s3 import S3Storage
from postloop.config import Settings
from postloop.ports import Storage
from tests.integration.conftest import db, engine  # noqa: F401  (fixtures)


@pytest.fixture(autouse=True)
def clean_state(engine: Engine) -> Iterator[None]:  # noqa: F811
    State(engine).clear()
    yield
    State(engine).clear()


@pytest.fixture(params=["fake"])
def clock(request: pytest.FixtureRequest, engine: Engine) -> FakeClock:  # noqa: F811
    c = FakeClock(engine)
    c.set(START)  # a set clock stands still; unset it follows real time
    return c


@pytest.fixture(params=["fake", "s3"])
def storage(request: pytest.FixtureRequest, tmp_path: Path) -> Iterator[Storage]:
    if request.param == "fake":
        yield FakeStorage(tmp_path)
        return
    with mock_aws():  # S3 in memory, no network
        s3 = S3Storage(Settings(s3_endpoint_url="", s3_access_key_id="k", s3_secret_access_key="s"))
        s3.client.create_bucket(Bucket=s3.bucket)
        yield s3


@pytest.fixture(params=["fake"])
def mailer(request: pytest.FixtureRequest, engine: Engine) -> FakeMailer:  # noqa: F811
    return FakeMailer(engine)


@pytest.fixture(params=["fake"])
def media_source(request: pytest.FixtureRequest, engine: Engine) -> FakeMediaSource:  # noqa: F811
    return FakeMediaSource(engine)


@pytest.fixture(params=["fake"])
def instagram(request: pytest.FixtureRequest, engine: Engine) -> FakeInstagram:  # noqa: F811
    return FakeInstagram(engine, FakeClock(engine))


@pytest.fixture(params=["fake"])
def gateway(request: pytest.FixtureRequest, engine: Engine) -> FakeModelGateway:  # noqa: F811
    return FakeModelGateway(engine)
