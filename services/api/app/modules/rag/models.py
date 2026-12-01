"""M03 RAG dataset, source, document, and block persistence models.

This module owns only M03 data.  It deliberately has no dependency on M05
execution tables or M06 evaluation/dossier models.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.core.utils import new_id, utcnow

DATASET_STATUSES = ("draft", "ingesting", "ready", "partial", "failed")
SOURCE_UPLOAD_STATUSES = ("uploaded", "stored", "rejected")
SOURCE_PARSE_STATUSES = (
    "not_started",
    "queued",
    "running",
    "succeeded",
    "partial",
    "failed",
    "cancelled",
)
DOCUMENT_SET_STATUSES = ("building", "ready", "partial", "failed")
BLOCK_TYPES = ("text", "heading", "code", "table", "figure", "list", "unknown")
PAGE_ROTATIONS = (0, 90, 180, 270)
PAGE_PARSE_STATUSES = ("succeeded", "empty", "no_text_layer", "failed")


def _values(values: tuple[str, ...]) -> str:
    return ", ".join(f"'{value}'" for value in values)


class RagDataset(Base):
    """A dataset aggregate; independent from any RAG Dossier."""

    __tablename__ = "rag_datasets"

    id: Mapped[str] = mapped_column(
        String(64), primary_key=True, default=lambda: new_id("rdst")
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            f"status IN ({_values(DATASET_STATUSES)})",
            name="ck_rag_datasets_status",
        ),
        Index("ix_rag_datasets_status_updated", "status", "updated_at"),
    )


class RagSource(Base):
    """Original source metadata.  B1 creates the schema only.

    Upload/storage/hash population belongs to B2; parse metadata belongs to B3.
    """

    __tablename__ = "rag_sources"

    id: Mapped[str] = mapped_column(
        String(64), primary_key=True, default=lambda: new_id("rsrc")
    )
    dataset_id: Mapped[str] = mapped_column(
        ForeignKey("rag_datasets.id", ondelete="RESTRICT"), nullable=False
    )
    original_filename: Mapped[str] = mapped_column(String(512), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(1024), nullable=False)
    media_type: Mapped[str] = mapped_column(String(128), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    upload_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="uploaded"
    )
    parse_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="not_started"
    )
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    parser_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    parser_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JSONB, nullable=False, default=dict
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    __table_args__ = (
        UniqueConstraint("id", "dataset_id", name="uq_rag_sources_id_dataset"),
        UniqueConstraint(
            "dataset_id", "sha256", name="uq_rag_sources_dataset_sha256"
        ),
        UniqueConstraint("storage_key", name="uq_rag_sources_storage_key"),
        CheckConstraint("size_bytes >= 0", name="ck_rag_sources_size_nonnegative"),
        CheckConstraint(
            "page_count IS NULL OR page_count >= 0",
            name="ck_rag_sources_page_count_nonnegative",
        ),
        CheckConstraint(
            f"upload_status IN ({_values(SOURCE_UPLOAD_STATUSES)})",
            name="ck_rag_sources_upload_status",
        ),
        CheckConstraint(
            f"parse_status IN ({_values(SOURCE_PARSE_STATUSES)})",
            name="ck_rag_sources_parse_status",
        ),
        Index("ix_rag_sources_dataset_parse", "dataset_id", "parse_status"),
    )


class RagDocumentSet(Base):
    """One immutable parse identity/configuration and its lifecycle state."""

    __tablename__ = "rag_document_sets"

    id: Mapped[str] = mapped_column(
        String(64), primary_key=True, default=lambda: new_id("rdset")
    )
    dataset_id: Mapped[str] = mapped_column(
        ForeignKey("rag_datasets.id", ondelete="RESTRICT"), nullable=False
    )
    supersedes_document_set_id: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    parse_run_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    parser_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    parser_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    parser_config: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    config_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    source_set_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="building")
    source_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    document_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    block_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed_source_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (
        UniqueConstraint("id", "dataset_id", name="uq_rag_document_sets_id_dataset"),
        ForeignKeyConstraint(
            ["supersedes_document_set_id", "dataset_id"],
            ["rag_document_sets.id", "rag_document_sets.dataset_id"],
            name="fk_rag_document_sets_supersedes_dataset",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            f"status IN ({_values(DOCUMENT_SET_STATUSES)})",
            name="ck_rag_document_sets_status",
        ),
        CheckConstraint("source_count >= 0", name="ck_rag_document_sets_source_count"),
        CheckConstraint(
            "document_count >= 0", name="ck_rag_document_sets_document_count"
        ),
        CheckConstraint("block_count >= 0", name="ck_rag_document_sets_block_count"),
        CheckConstraint(
            "failed_source_count >= 0",
            name="ck_rag_document_sets_failed_source_count",
        ),
        Index("ix_rag_document_sets_dataset_created", "dataset_id", "created_at"),
        Index(
            "ux_rag_document_sets_parse_run",
            "parse_run_id",
            unique=True,
            postgresql_where=text("parse_run_id IS NOT NULL"),
        ),
    )


class RagDocument(Base):
    """A canonical document belonging to one Dataset and DocumentSet."""

    __tablename__ = "rag_documents"

    id: Mapped[str] = mapped_column(
        String(64), primary_key=True, default=lambda: new_id("rdoc")
    )
    document_set_id: Mapped[str] = mapped_column(String(64), nullable=False)
    dataset_id: Mapped[str] = mapped_column(
        ForeignKey("rag_datasets.id", ondelete="RESTRICT"), nullable=False
    )
    source_id: Mapped[str] = mapped_column(String(64), nullable=False)
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str | None] = mapped_column(String(500), nullable=True)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    char_count: Mapped[int] = mapped_column(Integer, nullable=False)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JSONB, nullable=False, default=dict
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["source_id", "dataset_id"],
            ["rag_sources.id", "rag_sources.dataset_id"],
            name="fk_rag_documents_source_dataset",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["document_set_id", "dataset_id"],
            ["rag_document_sets.id", "rag_document_sets.dataset_id"],
            name="fk_rag_documents_document_set_dataset",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "dataset_id", name="uq_rag_documents_id_dataset"),
        UniqueConstraint(
            "id", "document_set_id", name="uq_rag_documents_id_document_set"
        ),
        UniqueConstraint(
            "document_set_id",
            "source_id",
            name="uq_rag_documents_document_set_source",
        ),
        CheckConstraint("ordinal >= 1", name="ck_rag_documents_ordinal_positive"),
        CheckConstraint("char_count >= 0", name="ck_rag_documents_char_count"),
        CheckConstraint(
            "page_count IS NULL OR page_count >= 0",
            name="ck_rag_documents_page_count_nonnegative",
        ),
        Index("ix_rag_documents_document_set", "document_set_id"),
    )


class RagDocumentPage(Base):
    """A physical PDF page of a RagDocument.

    B1 immutable parsed-content style: rows are only written while the owning
    DocumentSet is ``building``; there is no mutable ``updated_at`` column.
    TXT/Markdown logical pages never create rows here.
    """

    __tablename__ = "rag_document_pages"

    id: Mapped[str] = mapped_column(
        String(64), primary_key=True, default=lambda: new_id("rdpg")
    )
    document_id: Mapped[str] = mapped_column(
        ForeignKey(
            "rag_documents.id",
            name="fk_rag_document_pages_document",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    page_no: Mapped[int] = mapped_column(Integer, nullable=False)
    printed_page_label: Mapped[str | None] = mapped_column(String(200), nullable=True)
    width_pt: Mapped[Decimal | None] = mapped_column(Numeric(10, 3), nullable=True)
    height_pt: Mapped[Decimal | None] = mapped_column(Numeric(10, 3), nullable=True)
    rotation: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    char_start: Mapped[int] = mapped_column(Integer, nullable=False)
    char_end: Mapped[int] = mapped_column(Integer, nullable=False)
    parse_status: Mapped[str] = mapped_column(String(32), nullable=False)
    warnings: Mapped[list[Any]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JSONB, nullable=False, default=dict
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (
        UniqueConstraint(
            "document_id", "page_no", name="uq_rag_document_pages_document_page"
        ),
        CheckConstraint(
            "page_no >= 1", name="ck_rag_document_pages_page_no_positive"
        ),
        CheckConstraint(
            f"rotation IN {PAGE_ROTATIONS}",
            name="ck_rag_document_pages_rotation",
        ),
        CheckConstraint(
            "char_start >= 0", name="ck_rag_document_pages_char_start"
        ),
        CheckConstraint(
            "char_end >= char_start", name="ck_rag_document_pages_char_range"
        ),
        CheckConstraint(
            f"parse_status IN ({_values(PAGE_PARSE_STATUSES)})",
            name="ck_rag_document_pages_parse_status",
        ),
        CheckConstraint(
            "width_pt IS NULL OR width_pt >= 0",
            name="ck_rag_document_pages_width_nonnegative",
        ),
        CheckConstraint(
            "height_pt IS NULL OR height_pt >= 0",
            name="ck_rag_document_pages_height_nonnegative",
        ),
        CheckConstraint(
            "jsonb_typeof(warnings) = 'array'",
            name="ck_rag_document_pages_warnings_array",
        ),
    )


class RagDocumentBlock(Base):
    """A structured, independently queryable piece of a Document."""

    __tablename__ = "rag_document_blocks"

    id: Mapped[str] = mapped_column(
        String(64), primary_key=True, default=lambda: new_id("rblk")
    )
    document_id: Mapped[str] = mapped_column(
        ForeignKey("rag_documents.id", ondelete="RESTRICT"), nullable=False
    )
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    block_type: Mapped[str] = mapped_column(String(32), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    page_no: Mapped[int | None] = mapped_column(Integer, nullable=True)
    char_start: Mapped[int] = mapped_column(Integer, nullable=False)
    char_end: Mapped[int] = mapped_column(Integer, nullable=False)
    heading_path: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    bbox: Mapped[list[float] | None] = mapped_column(JSONB, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JSONB, nullable=False, default=dict
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["document_id", "page_no"],
            ["rag_document_pages.document_id", "rag_document_pages.page_no"],
            name="fk_rag_document_blocks_document_page",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "document_id", "ordinal", name="uq_rag_document_blocks_document_ordinal"
        ),
        CheckConstraint(
            "ordinal >= 1", name="ck_rag_document_blocks_ordinal_positive"
        ),
        CheckConstraint(
            "char_start >= 0", name="ck_rag_document_blocks_char_start"
        ),
        CheckConstraint(
            "char_end >= char_start", name="ck_rag_document_blocks_char_range"
        ),
        CheckConstraint(
            "page_no IS NULL OR page_no >= 1",
            name="ck_rag_document_blocks_page_no_positive",
        ),
        CheckConstraint(
            f"block_type IN ({_values(BLOCK_TYPES)})",
            name="ck_rag_document_blocks_block_type",
        ),
        Index("ix_rag_document_blocks_document_page", "document_id", "page_no"),
    )
