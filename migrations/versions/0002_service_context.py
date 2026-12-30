"""Services, their notes and dependencies"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    op.create_table(
        "services",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.Text, nullable=False, unique=True),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("what_it_does", sa.Text, nullable=False),
    )
    # One row for each version of the notes. The newest row is the current one.
    op.create_table(
        "service_notes",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("service_id", sa.Integer, sa.ForeignKey("services.id"), nullable=False),
        sa.Column("notes", sa.Text, nullable=False),
        sa.Column("created_at", sa.Text, nullable=False),
    )
    op.create_index("service_notes_service", "service_notes", ["service_id", "id"])
    op.create_table(
        "dependencies",
        sa.Column("service_id", sa.Integer, sa.ForeignKey("services.id"), primary_key=True),
        sa.Column("depends_on_id", sa.Integer, sa.ForeignKey("services.id"), primary_key=True),
    )


def downgrade() -> None:
    op.drop_table("dependencies")
    op.drop_table("service_notes")
    op.drop_table("services")
