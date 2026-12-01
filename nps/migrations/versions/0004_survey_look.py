"""add surveys.look: which CSS preset the survey renders with"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade() -> None:
    with op.batch_alter_table("surveys") as batch:
        batch.add_column(sa.Column("look", sa.String(20), nullable=False, server_default="default"))


def downgrade() -> None:
    with op.batch_alter_table("surveys") as batch:
        batch.drop_column("look")
