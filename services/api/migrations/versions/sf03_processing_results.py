"""Personal Knowledge SF-03: immutable processing results and provenance.

Revision ID: sf03_processing
Revises: sf02_page_version
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "sf03_processing"
down_revision = "sf02_page_version"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "processing_results",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("execution_run_id", sa.String(length=64), nullable=False),
        sa.Column("execution_job_id", sa.String(length=64), nullable=True),
        sa.Column("result_key", sa.String(length=128), nullable=False),
        sa.Column("result_type", sa.String(length=32), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("source_refs", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "result_type = 'page_content'",
            name="ck_processing_results_result_type",
        ),
        sa.ForeignKeyConstraint(["execution_run_id"], ["execution_runs.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["execution_job_id", "execution_run_id"],
            ["execution_jobs.id", "execution_jobs.run_id"],
            name="fk_processing_results_job_run",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("execution_run_id", "result_key", name="uq_processing_results_run_key"),
    )
    op.create_index(
        "ix_processing_results_run_created",
        "processing_results",
        ["execution_run_id", "created_at"],
    )
    op.create_index(
        "ix_processing_results_job",
        "processing_results",
        ["execution_job_id"],
        postgresql_where=sa.text("execution_job_id IS NOT NULL"),
    )

    op.create_table(
        "page_version_sources",
        sa.Column("page_version_id", sa.String(length=64), nullable=False),
        sa.Column("processing_result_id", sa.String(length=64), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False, server_default="primary"),
        sa.ForeignKeyConstraint(["page_version_id"], ["page_versions.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["processing_result_id"], ["processing_results.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("page_version_id", "processing_result_id", "role"),
    )
    op.create_index(
        "ix_page_version_sources_result",
        "page_version_sources",
        ["processing_result_id"],
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION reject_processing_result_mutation() RETURNS trigger AS $$
        BEGIN
          IF TG_OP = 'DELETE' THEN
            RAISE EXCEPTION 'processing_results are immutable';
          END IF;
          IF (NEW.id, NEW.execution_run_id, NEW.execution_job_id, NEW.result_key,
              NEW.result_type, NEW.payload, NEW.source_refs, NEW.content_hash, NEW.created_at)
             IS DISTINCT FROM
             (OLD.id, OLD.execution_run_id, OLD.execution_job_id, OLD.result_key,
              OLD.result_type, OLD.payload, OLD.source_refs, OLD.content_hash, OLD.created_at)
          THEN
            RAISE EXCEPTION 'processing_results are immutable';
          END IF;
          RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_processing_results_immutable
        BEFORE UPDATE OR DELETE ON processing_results
        FOR EACH ROW EXECUTE FUNCTION reject_processing_result_mutation();
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_page_version_sources_immutable
        BEFORE UPDATE OR DELETE ON page_version_sources
        FOR EACH ROW EXECUTE FUNCTION reject_any_mutation();
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_page_version_sources_immutable ON page_version_sources")
    op.execute("DROP TRIGGER IF EXISTS trg_processing_results_immutable ON processing_results")
    op.execute("DROP FUNCTION IF EXISTS reject_processing_result_mutation()")
    op.drop_table("page_version_sources")
    op.drop_table("processing_results")
