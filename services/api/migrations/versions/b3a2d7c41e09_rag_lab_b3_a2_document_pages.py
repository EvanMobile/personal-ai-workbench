"""rag lab b3 a2 document pages

Revision ID: b3a2d7c41e09
Revises: 8e66bec94618
Create Date: 2026-12-02 00:00:00.000000

B3-A2 Page / Block schema increment.  This migration only creates Schema; it
performs no data cleanup or destructive data transform.

Preflight (static reminder for the authorized migration operator, not executed
here):
  - Confirm no existing rag_document_blocks row has a non-null page_no without
    a matching physical page row once rag_document_pages is backfilled.
  - This migration intentionally does not backfill Page rows.  Any existing
    physical block data must be reconciled by an Owner-authorized task first.
  - The composite Block FK uses PostgreSQL's default MATCH SIMPLE semantics, so
    TXT Blocks with page_no IS NULL remain valid and are not checked.
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "b3a2d7c41e09"
down_revision: Union[str, None] = "8e66bec94618"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "rag_document_pages",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("document_id", sa.String(length=64), nullable=False),
        sa.Column("page_no", sa.Integer(), nullable=False),
        sa.Column("printed_page_label", sa.String(length=200), nullable=True),
        sa.Column("width_pt", sa.Numeric(precision=10, scale=3), nullable=True),
        sa.Column("height_pt", sa.Numeric(precision=10, scale=3), nullable=True),
        sa.Column("rotation", sa.Integer(), nullable=False),
        sa.Column("char_start", sa.Integer(), nullable=False),
        sa.Column("char_end", sa.Integer(), nullable=False),
        sa.Column("parse_status", sa.String(length=32), nullable=False),
        sa.Column(
            "warnings", postgresql.JSONB(astext_type=sa.Text()), nullable=False
        ),
        sa.Column(
            "metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "page_no >= 1", name="ck_rag_document_pages_page_no_positive"
        ),
        sa.CheckConstraint(
            "rotation IN (0, 90, 180, 270)",
            name="ck_rag_document_pages_rotation",
        ),
        sa.CheckConstraint(
            "char_start >= 0", name="ck_rag_document_pages_char_start"
        ),
        sa.CheckConstraint(
            "char_end >= char_start", name="ck_rag_document_pages_char_range"
        ),
        sa.CheckConstraint(
            "parse_status IN ('succeeded', 'empty', 'no_text_layer', 'failed')",
            name="ck_rag_document_pages_parse_status",
        ),
        sa.CheckConstraint(
            "width_pt IS NULL OR width_pt >= 0",
            name="ck_rag_document_pages_width_nonnegative",
        ),
        sa.CheckConstraint(
            "height_pt IS NULL OR height_pt >= 0",
            name="ck_rag_document_pages_height_nonnegative",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(warnings) = 'array'",
            name="ck_rag_document_pages_warnings_array",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["rag_documents.id"],
            name="fk_rag_document_pages_document",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "document_id", "page_no", name="uq_rag_document_pages_document_page"
        ),
    )

    op.create_index(
        "ux_rag_document_sets_parse_run",
        "rag_document_sets",
        ["parse_run_id"],
        unique=True,
        postgresql_where=sa.text("parse_run_id IS NOT NULL"),
    )

    op.create_foreign_key(
        "fk_rag_document_blocks_document_page",
        "rag_document_blocks",
        "rag_document_pages",
        ["document_id", "page_no"],
        ["document_id", "page_no"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_rag_document_blocks_document_page",
        "rag_document_blocks",
        type_="foreignkey",
    )
    op.drop_index(
        "ux_rag_document_sets_parse_run", table_name="rag_document_sets"
    )
    op.drop_table("rag_document_pages")
