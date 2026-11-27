from sqlalchemy import Engine, text

from postloop.seed import seed
from tests.integration.conftest import _wipe


def test_seed_is_repeatable(engine: Engine) -> None:
    _wipe(engine)
    seed(engine)
    seed(engine)
    with engine.connect() as c:
        rows = c.execute(
            text(
                'SELECT u.email, m.role FROM membership m JOIN "user" u ON u.id = m.user_id '
                "JOIN workspace w ON w.id = m.workspace_id WHERE w.name = 'Demo-Shop' ORDER BY 1"
            )
        ).all()
        assert c.scalar(text("SELECT count(*) FROM workspace")) == 1
    assert rows == [
        ("demo-freigeber@example.com", "approver"),
        ("demo-inhaber@example.com", "owner"),
    ]
    _wipe(engine)
