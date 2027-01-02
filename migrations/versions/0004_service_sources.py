"""Where the source code of each service is"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade() -> None:
    # JSON list. Example: [{"kind": "code", "repo": "owner/name", "path": "app/todo/api"}]
    op.add_column("services", sa.Column("sources", sa.Text, nullable=False, server_default="[]"))


def downgrade() -> None:
    op.drop_column("services", "sources")
