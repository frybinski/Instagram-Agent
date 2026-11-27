"""connected account of a connection

Revision ID: 0011
Revises: 0010
"""

import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("connection", sa.Column("external_id", sa.String(length=64), nullable=True))
    op.add_column("connection", sa.Column("display_name", sa.String(length=100), nullable=True))
    op.add_column("connection", sa.Column("picture_key", sa.Text(), nullable=True))
    op.create_index(
        "uq_connection_kind_external_id",
        "connection",
        ["kind", "external_id"],
        unique=True,
        postgresql_where=sa.text("external_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_connection_kind_external_id", table_name="connection")
    op.drop_column("connection", "picture_key")
    op.drop_column("connection", "display_name")
    op.drop_column("connection", "external_id")
