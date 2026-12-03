"""Personal Knowledge SF-01: dossier resource membership.

Revision ID: sf01_dossier_resources
Revises: b3a2d7c41e09
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "sf01_dossier_resources"
down_revision = "b3a2d7c41e09"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "dossier_resources",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("dossier_id", sa.String(length=64), nullable=False),
        sa.Column("resource_kind", sa.String(length=24), nullable=False),
        sa.Column("asset_id", sa.String(length=64), nullable=True),
        sa.Column("page_id", sa.String(length=64), nullable=True),
        sa.Column("raw_content_id", sa.String(length=64), nullable=True),
        sa.Column("artifact_id", sa.String(length=64), nullable=True),
        sa.Column("role", sa.String(length=32), nullable=True),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("added_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "resource_kind IN ('card','page','raw_content','artifact')",
            name="ck_dossier_resources_kind",
        ),
        sa.CheckConstraint(
            "num_nonnulls(asset_id, page_id, raw_content_id, artifact_id) = 1",
            name="ck_dossier_resources_exactly_one",
        ),
        sa.CheckConstraint(
            "(resource_kind = 'card' AND asset_id IS NOT NULL) OR "
            "(resource_kind = 'page' AND page_id IS NOT NULL) OR "
            "(resource_kind = 'raw_content' AND raw_content_id IS NOT NULL) OR "
            "(resource_kind = 'artifact' AND artifact_id IS NOT NULL)",
            name="ck_dossier_resources_kind_match",
        ),
        sa.ForeignKeyConstraint(["dossier_id"], ["dossiers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["asset_id"], ["knowledge_assets.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["page_id"], ["pages.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["raw_content_id"], ["raw_contents.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["artifact_id"], ["artifacts.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_dossier_resources_order", "dossier_resources", ["dossier_id", "position", "added_at"])
    op.create_index(
        "uq_dossier_resources_card",
        "dossier_resources",
        ["dossier_id", "asset_id"],
        unique=True,
        postgresql_where=sa.text("asset_id IS NOT NULL"),
    )
    op.create_index(
        "uq_dossier_resources_page",
        "dossier_resources",
        ["dossier_id", "page_id"],
        unique=True,
        postgresql_where=sa.text("page_id IS NOT NULL"),
    )
    op.create_index(
        "uq_dossier_resources_raw",
        "dossier_resources",
        ["dossier_id", "raw_content_id"],
        unique=True,
        postgresql_where=sa.text("raw_content_id IS NOT NULL"),
    )
    op.create_index(
        "uq_dossier_resources_artifact",
        "dossier_resources",
        ["dossier_id", "artifact_id"],
        unique=True,
        postgresql_where=sa.text("artifact_id IS NOT NULL"),
    )
    op.create_index(
        "ix_dossier_resources_page",
        "dossier_resources",
        ["page_id"],
        postgresql_where=sa.text("page_id IS NOT NULL"),
    )
    op.create_index(
        "ix_dossier_resources_artifact",
        "dossier_resources",
        ["artifact_id"],
        postgresql_where=sa.text("artifact_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_table("dossier_resources")
