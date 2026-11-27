from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import Engine

from postloop.adapters.fake.basics import FakeClock, FakeMailer, FakeMediaSource, FakeStorage
from postloop.adapters.fake.instagram import FakeInstagram
from postloop.adapters.fake.models import FakeModelGateway
from postloop.config import Settings
from postloop.ports import Clock, InstagramClient, Mailer, MediaSource, ModelGateway, Storage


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
