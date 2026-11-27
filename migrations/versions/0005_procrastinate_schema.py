"""job queue schema (procrastinate)

Revision ID: 0005
Revises: 0004

Library upgrades that change the queue schema need a new migration made from
`procrastinate schema --migrations-path`; never run `procrastinate schema --apply` by hand.
"""

from alembic import op
from procrastinate.schema import SchemaManager

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.get_bind().exec_driver_sql(SchemaManager.get_schema().replace("%", "%%"))


def downgrade() -> None:
    conn = op.get_bind()
    conn.exec_driver_sql(
        "DROP TABLE IF EXISTS procrastinate_events, procrastinate_periodic_defers, "
        "procrastinate_jobs, procrastinate_workers CASCADE"
    )
    conn.exec_driver_sql(
        "DO $$ DECLARE r record; BEGIN "
        "FOR r IN SELECT oid::regprocedure AS f FROM pg_proc "
        "WHERE proname LIKE 'procrastinate\\_%%' "
        "LOOP EXECUTE 'DROP FUNCTION ' || r.f || ' CASCADE'; END LOOP; END $$"
    )
    conn.exec_driver_sql(
        "DROP TYPE IF EXISTS procrastinate_job_to_defer_v2, procrastinate_lock_mode, "
        "procrastinate_job_event_type, procrastinate_job_status CASCADE"
    )
