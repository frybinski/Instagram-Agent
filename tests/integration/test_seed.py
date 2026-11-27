from pathlib import Path

from sqlalchemy import Engine, text

from postloop.adapters.fake.basics import FakeStorage
from postloop.config import Settings
from postloop.seed import seed
from postloop.wiring import build_ports
from tests.integration.conftest import _wipe


def test_seed_is_repeatable(engine: Engine, tmp_path: Path) -> None:
    _wipe(engine)
    ports = build_ports(Settings(fake_mode=True), engine)
    ports.storage = FakeStorage(tmp_path)
    seed(engine, ports)
    seed(engine, ports)
    with engine.connect() as c:
        rows = c.execute(
            text(
                'SELECT u.email, m.role FROM membership m JOIN "user" u ON u.id = m.user_id '
                "JOIN workspace w ON w.id = m.workspace_id WHERE w.name = 'Demo-Shop' ORDER BY 1"
            )
        ).all()
        assert c.scalar(text("SELECT count(*) FROM workspace")) == 1
        # 20 pictures, each tagged, each with its files in the storage
        assert c.scalar(text("SELECT count(*) FROM media_asset WHERE status = 'ready'")) == 20
        assert c.scalar(text("SELECT count(DISTINCT asset_id) FROM asset_tag")) == 20
        assert c.scalar(text("SELECT count(DISTINCT width || 'x' || height) FROM media_asset")) == 5
        keys = c.execute(text("SELECT jpeg_key, thumb_key FROM media_asset")).all()
    assert all(ports.storage.get(k)[:2] == b"\xff\xd8" for pair in keys for k in pair)
    assert rows == [
        ("demo-freigeber@example.com", "approver"),
        ("demo-inhaber@example.com", "owner"),
    ]
    _wipe(engine)
