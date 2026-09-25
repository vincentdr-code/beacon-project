"""add responses.is_demo for removable sample data"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    with op.batch_alter_table("responses") as batch:
        batch.add_column(
            sa.Column("is_demo", sa.Boolean, nullable=False, server_default=sa.false())
        )
    op.create_index("ix_responses_is_demo", "responses", ["is_demo"])


def downgrade() -> None:
    op.drop_index("ix_responses_is_demo", table_name="responses")
    with op.batch_alter_table("responses") as batch:
        batch.drop_column("is_demo")
