"""Personal Knowledge SF-04: typed Artifact ownership.

Revision ID: sf04_artifact_owner
Revises: sf03_processing
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "sf04_artifact_owner"
down_revision = "sf03_processing"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("artifacts", sa.Column("asset_id", sa.String(length=64), nullable=True))
    op.add_column("artifacts", sa.Column("page_id", sa.String(length=64), nullable=True))
    op.execute(
        "UPDATE artifacts a SET asset_id = a.target_id "
        "WHERE a.target_type = 'knowledge_asset' AND a.target_id IS NOT NULL "
        "AND EXISTS (SELECT 1 FROM knowledge_assets ka WHERE ka.id = a.target_id)"
    )
    op.create_foreign_key(
        "fk_artifacts_asset",
        "artifacts",
        "knowledge_assets",
        ["asset_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_artifacts_page",
        "artifacts",
        "pages",
        ["page_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_check_constraint(
        "ck_artifacts_owner_at_most_one",
        "artifacts",
        "num_nonnulls(asset_id, page_id) <= 1",
    )
    op.create_index(
        "ix_artifacts_asset",
        "artifacts",
        ["asset_id"],
        postgresql_where=sa.text("asset_id IS NOT NULL"),
    )
    op.create_index(
        "ix_artifacts_page",
        "artifacts",
        ["page_id"],
        postgresql_where=sa.text("page_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("ix_artifacts_page", table_name="artifacts")
    op.drop_index("ix_artifacts_asset", table_name="artifacts")
    op.drop_constraint("ck_artifacts_owner_at_most_one", "artifacts", type_="check")
    op.drop_constraint("fk_artifacts_page", "artifacts", type_="foreignkey")
    op.drop_constraint("fk_artifacts_asset", "artifacts", type_="foreignkey")
    op.drop_column("artifacts", "page_id")
    op.drop_column("artifacts", "asset_id")
