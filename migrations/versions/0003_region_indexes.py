"""Index regional evidence retrieval and historical comparisons."""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None
INDEXES = [
    (
        "ix_forecasts_region_pollutant_valid_issued",
        "forecasts",
        ["region", "pollutant", "valid_at", "issued_at"],
    ),
    (
        "ix_analysis_region_kind_at",
        "analysis_results",
        ["region", "kind", "computed_at"],
    ),
    (
        "ix_evaluation_region_pollutant_valid",
        "model_evaluations",
        ["region", "pollutant", "valid_at"],
    ),
    ("ix_mission_region_created", "community_missions", ["region", "created_at"]),
]


def upgrade():
    for name, table, cols in INDEXES:
        op.create_index(name, table, cols)


def downgrade():
    for name, table, _ in reversed(INDEXES):
        op.drop_index(name, table_name=table)
