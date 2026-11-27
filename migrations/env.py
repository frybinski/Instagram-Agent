from alembic import context
from sqlalchemy import create_engine

import postloop.models  # noqa: F401  (registers tables)
from postloop.config import get_settings
from postloop.db.base import Base

# Tests pass an existing connection via config.attributes["connection"].
connection = context.config.attributes.get("connection")
url = get_settings().database_url


def include_object(obj, name, type_, reflected, compare_to):  # type: ignore[no-untyped-def]
    # the queue schema belongs to procrastinate, not to our models
    return not (type_ == "table" and name.startswith("procrastinate_"))


def run(conn) -> None:  # type: ignore[no-untyped-def]
    context.configure(
        connection=conn,
        target_metadata=Base.metadata,
        compare_type=True,
        include_object=include_object,
    )
    with context.begin_transaction():
        context.run_migrations()


if connection is not None:
    run(connection)
else:
    with create_engine(url).connect() as conn:
        run(conn)
