from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import Engine

from postloop.adapters.fake.basics import FakeClock, FakeMailer, FakeMediaSource, FakeStorage
from postloop.adapters.fake.instagram import FakeInstagram
from postloop.adapters.fake.models import FakeModelGateway
from postloop.adapters.instagram import MetaInstagram
from postloop.adapters.models.gateway import Gateway
from postloop.adapters.system_clock import SystemClock
from postloop.config import Settings
from postloop.ports import Clock, InstagramClient, Mailer, MediaSource, ModelGateway, Storage
from postloop.secrets import SecretBox


class NotBuiltError(RuntimeError):
    pass


@dataclass
class Ports:
    clock: Clock
    storage: Storage
    mailer: Mailer
    media_source: MediaSource
    instagram: InstagramClient
    models: ModelGateway


def build_gateway(settings: Settings, engine: Engine) -> Gateway:
    """The real model gateway. It joins build_ports once every port has a real adapter."""
    return Gateway(engine, SystemClock(), SecretBox(settings))


def build_instagram(settings: Settings) -> MetaInstagram:
    """The real Instagram client. It joins build_ports once it can read and publish as well."""
    return MetaInstagram(settings, SystemClock())


def build_ports(settings: Settings, engine: Engine) -> Ports:
    """The only place that decides which implementations are used."""
    if not settings.fake_mode:
        raise NotBuiltError("Echte Adapter sind noch nicht gebaut (kommen in späteren Paketen).")
    clock = FakeClock(engine)
    return Ports(
        clock,
        FakeStorage(Path(".fake-storage")),
        FakeMailer(engine),
        FakeMediaSource(engine),
        FakeInstagram(engine, clock),
        FakeModelGateway(engine),
    )
