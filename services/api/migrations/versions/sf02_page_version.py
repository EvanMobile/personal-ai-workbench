"""Personal Knowledge SF-02: Page/PageVersion versioning and immutability.

Revision ID: sf02_page_version
Revises: sf01_dossier_resources
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "sf02_page_version"
down_revision = "sf01_dossier_resources"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("pages", sa.Column("current_version_id", sa.String(length=64), nullable=True))
    op.add_column("pages", sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True))

    # Dossier is optional context, not ownership. Existing pages.dossier_id was
    # NOT NULL + ON DELETE CASCADE; align it with the ORM (nullable + SET NULL).
    op.drop_constraint("pages_dossier_id_fkey", "pages", type_="foreignkey")
    op.alter_column(
        "pages",
        "dossier_id",
        existing_type=sa.String(length=64),
        nullable=True,
    )
    op.create_foreign_key(
        "fk_pages_dossier",
        "pages",
        "dossiers",
        ["dossier_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.add_column(
        "page_versions",
        sa.Column("origin", sa.String(length=16), nullable=False, server_default="generated"),
    )
    op.add_column("page_versions", sa.Column("origin_dossier_id", sa.String(length=64), nullable=True))
    op.add_column("page_versions", sa.Column("created_by", sa.String(length=64), nullable=True))
    op.add_column("page_versions", sa.Column("note", sa.Text(), nullable=True))
    op.add_column("page_versions", sa.Column("base_version_id", sa.String(length=64), nullable=True))
    op.create_check_constraint(
        "ck_page_versions_origin",
        "page_versions",
        "origin IN ('generated','manual','mixed')",
    )

    op.create_table(
        "page_version_assets",
        sa.Column("page_version_id", sa.String(length=64), nullable=False),
        sa.Column("asset_id", sa.String(length=64), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False, server_default="source"),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.ForeignKeyConstraint(
            ["page_version_id"], ["page_versions.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["asset_id"], ["knowledge_assets.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("page_version_id", "asset_id", "role"),
    )
    op.create_index("ix_page_version_assets_asset", "page_version_assets", ["asset_id"])
    op.create_index(
        "ix_page_version_assets_version",
        "page_version_assets",
        ["page_version_id", "position"],
    )

    # Existing DB FK was CASCADE; immutable versions require RESTRICT.
    op.drop_constraint("page_versions_page_id_fkey", "page_versions", type_="foreignkey")
    op.create_foreign_key(
        "fk_page_versions_page",
        "page_versions",
        "pages",
        ["page_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    op.create_unique_constraint(
        "uq_page_versions_id_page", "page_versions", ["id", "page_id"]
    )
    op.create_unique_constraint(
        "uq_page_versions_page_version", "page_versions", ["page_id", "version"]
    )
    op.create_foreign_key(
        "fk_pages_current_version_same_page",
        "pages",
        "page_versions",
        ["current_version_id", "id"],
        ["id", "page_id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_page_versions_base_same_page",
        "page_versions",
        "page_versions",
        ["base_version_id", "page_id"],
        ["id", "page_id"],
        ondelete="RESTRICT",
    )
    op.create_index("ix_pages_current_version", "pages", ["current_version_id"])
    op.create_index(
        "ix_pages_active_updated",
        "pages",
        ["updated_at"],
        postgresql_where=sa.text("deleted_at IS NULL"),
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION reject_any_mutation() RETURNS trigger AS $$
        BEGIN
          RAISE EXCEPTION '% is immutable', TG_TABLE_NAME;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_page_versions_immutable
        BEFORE UPDATE OR DELETE ON page_versions
        FOR EACH ROW EXECUTE FUNCTION reject_any_mutation();
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_page_version_assets_immutable
        BEFORE UPDATE OR DELETE ON page_version_assets
        FOR EACH ROW EXECUTE FUNCTION reject_any_mutation();
        """
    )


def downgrade() -> None:
    # Alembic runs this migration inside context.begin_transaction(); the lock
    # is therefore held until the migration transaction ends (commit/rollback).
    # ACCESS EXCLUSIVE blocks concurrent writes and prevents new NULL Pages
    # between the check and the NOT NULL restoration.
    bind = op.get_bind()
    bind.execute(sa.text("LOCK TABLE pages IN ACCESS EXCLUSIVE MODE"))

    # Restoring NOT NULL would lose the meaning of Dossier-less Pages. Fail
    # before any schema change if such rows exist; never delete or backfill.
    null_dossier_pages = bind.execute(
        sa.text("SELECT count(*) FROM pages WHERE dossier_id IS NULL")
    ).scalar()
    if null_dossier_pages:
        raise RuntimeError(
            "Cannot downgrade sf02_page_version: "
            f"{null_dossier_pages} pages have dossier_id NULL. "
            "Assign a Dossier explicitly before downgrading; no data was modified."
        )

    op.execute("DROP TRIGGER IF EXISTS trg_page_version_assets_immutable ON page_version_assets")
    op.execute("DROP TRIGGER IF EXISTS trg_page_versions_immutable ON page_versions")
    op.execute("DROP FUNCTION IF EXISTS reject_any_mutation()")

    op.drop_index("ix_pages_active_updated", table_name="pages")
    op.drop_index("ix_pages_current_version", table_name="pages")
    op.drop_constraint("fk_page_versions_base_same_page", "page_versions", type_="foreignkey")
    op.drop_constraint("fk_pages_current_version_same_page", "pages", type_="foreignkey")
    op.drop_constraint("uq_page_versions_page_version", "page_versions", type_="unique")
    op.drop_constraint("uq_page_versions_id_page", "page_versions", type_="unique")
    op.drop_constraint("fk_page_versions_page", "page_versions", type_="foreignkey")
    op.create_foreign_key(
        "page_versions_page_id_fkey",
        "page_versions",
        "pages",
        ["page_id"],
        ["id"],
        ondelete="CASCADE",
    )

    op.drop_table("page_version_assets")
    op.drop_constraint("ck_page_versions_origin", "page_versions", type_="check")
    op.drop_column("page_versions", "base_version_id")
    op.drop_column("page_versions", "note")
    op.drop_column("page_versions", "created_by")
    op.drop_column("page_versions", "origin_dossier_id")
    op.drop_column("page_versions", "origin")
    op.drop_constraint("fk_pages_dossier", "pages", type_="foreignkey")
    op.alter_column(
        "pages",
        "dossier_id",
        existing_type=sa.String(length=64),
        nullable=False,
    )
    op.create_foreign_key(
        "pages_dossier_id_fkey",
        "pages",
        "dossiers",
        ["dossier_id"],
        ["id"],
        ondelete="CASCADE",
    )

    op.drop_column("pages", "deleted_at")
    op.drop_column("pages", "current_version_id")
