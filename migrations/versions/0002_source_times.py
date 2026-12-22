"""Separate provider update time from observation time."""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("measurements") as batch:
        batch.add_column(sa.Column("reported_at", sa.String(240), nullable=True))
        batch.alter_column("observed_at", existing_type=sa.String(240), nullable=True)
    op.execute(
        "UPDATE measurements SET reported_at = observed_at, observed_at = NULL WHERE provider = 'CPCB'"
    )


def downgrade():
    op.execute(
        "UPDATE measurements SET observed_at = COALESCE(reported_at,retrieved_at) WHERE observed_at IS NULL"
    )
    with op.batch_alter_table("measurements") as batch:
        batch.alter_column("observed_at", existing_type=sa.String(240), nullable=False)
        batch.drop_column("reported_at")
