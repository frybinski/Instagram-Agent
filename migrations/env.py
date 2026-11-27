from alembic import context
from sqlalchemy import create_engine

import postloop.models  # noqa: F401  (registers tables)
from postloop.config import get_settings
from postloop.db.base import Base

# Tests pass an existing connection via config.attributes["connection"].
connection = context.config.attributes.get("connection")
url = get_settings().database_url


def run(conn) -> None:  # type: ignore[no-untyped-def]
    context.configure(connection=conn, target_metadata=Base.metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


if connection is not None:
    run(connection)
else:
    with create_engine(url).connect() as conn:
        run(conn)
