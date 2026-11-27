"""Contract suites run against every implementation of a port. Real adapters add themselves to the
`params` lists below when they exist."""

from collections.abc import Iterator
from pathlib import Path

import pytest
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


@pytest.fixture(params=["fake"])
def storage(request: pytest.FixtureRequest, tmp_path: Path) -> FakeStorage:
    return FakeStorage(tmp_path)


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
