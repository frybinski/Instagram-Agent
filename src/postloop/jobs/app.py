import procrastinate

from postloop.config import get_settings

# The queue lives in PostgreSQL (tables created by Alembic migration 0005). Tasks are imported
# from postloop.jobs.tasks by the worker.
queue = procrastinate.App(
    connector=procrastinate.PsycopgConnector(
        conninfo=get_settings().database_url.replace("postgresql+psycopg://", "postgresql://")
    ),
    import_paths=["postloop.jobs.tasks"],
)
