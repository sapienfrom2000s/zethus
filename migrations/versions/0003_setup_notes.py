"""The user's notes about their setup, for the system prompt"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade() -> None:
    # Only one row, with id 1.
    op.create_table(
        "setup_notes",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("notes", sa.Text, nullable=False),
    )


def downgrade() -> None:
    op.drop_table("setup_notes")
