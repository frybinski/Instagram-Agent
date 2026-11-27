"""tag_error: stored JSON null becomes SQL NULL

Revision ID: 0010
Revises: 0009

Before this revision, clearing the column from Python stored the JSON value null; pictures in
that state were invisible to the catch-up run. The model now writes SQL NULL; this repairs rows.
"""

from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("UPDATE media_asset SET tag_error = NULL WHERE jsonb_typeof(tag_error) = 'null'")


def downgrade() -> None:
    pass  # nothing to undo: both forms mean "no error"
