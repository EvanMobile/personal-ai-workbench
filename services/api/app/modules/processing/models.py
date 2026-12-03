"""Immutable processing results and PageVersion provenance."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.core.utils import new_id, utcnow


class ProcessingResult(Base):
    """A successful, immutable output produced by an M05 execution job.

    Execution state lives in execution_runs/jobs/attempts. This table never
    manages job lifecycle; it only records referenceable content results.
    """

    __tablename__ = "processing_results"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("prs_"))
    execution_run_id: Mapped[str] = mapped_column(
        ForeignKey("execution_runs.id", ondelete="RESTRICT"), nullable=False
    )
    execution_job_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    result_key: Mapped[str] = mapped_column(String(128), nullable=False)
    result_type: Mapped[str] = mapped_column(String(32), nullable=False, default="page_content")
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    source_refs: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, default=list)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    archived_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    __table_args__ = (
        UniqueConstraint("execution_run_id", "result_key", name="uq_processing_results_run_key"),
        CheckConstraint(
            "result_type = 'page_content'", name="ck_processing_results_result_type"
        ),
        # Job (if present) must belong to the same Run.
        ForeignKeyConstraint(
            ["execution_job_id", "execution_run_id"],
            ["execution_jobs.id", "execution_jobs.run_id"],
            name="fk_processing_results_job_run",
            ondelete="RESTRICT",
        ),
        Index("ix_processing_results_run_created", "execution_run_id", "created_at"),
        Index(
            "ix_processing_results_job",
            "execution_job_id",
            postgresql_where=text("execution_job_id IS NOT NULL"),
        ),
    )


class PageVersionSource(Base):
    """Immutable provenance link between a PageVersion and a ProcessingResult."""

    __tablename__ = "page_version_sources"

    page_version_id: Mapped[str] = mapped_column(
        ForeignKey("page_versions.id", ondelete="RESTRICT"), primary_key=True
    )
    processing_result_id: Mapped[str] = mapped_column(
        ForeignKey("processing_results.id", ondelete="RESTRICT"), primary_key=True
    )
    role: Mapped[str] = mapped_column(String(32), primary_key=True, default="primary")

    __table_args__ = (
        Index("ix_page_version_sources_result", "processing_result_id"),
    )
