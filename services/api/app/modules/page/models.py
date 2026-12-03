"""Page models: versioned rich documents independent of Dossier ownership."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.core.utils import new_id, utcnow


class Page(Base):
    __tablename__ = "pages"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("pag"))
    # Compatibility: Dossier is optional context, not ownership. Removed in SF-07.
    dossier_id: Mapped[str | None] = mapped_column(
        ForeignKey("dossiers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="published")
    # Legacy integer kept until SF-07 cleanup; current_version_id is canonical.
    current_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    current_version_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    __table_args__ = (
        # Current version must belong to the same Page. See SF-02 migration.
        ForeignKeyConstraint(
            ["current_version_id", "id"],
            ["page_versions.id", "page_versions.page_id"],
            name="fk_pages_current_version_same_page",
            ondelete="RESTRICT",
        ),
        Index("ix_pages_current_version", "current_version_id"),
        Index(
            "ix_pages_active_updated",
            "updated_at",
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )


class PageVersion(Base):
    __tablename__ = "page_versions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("pvs"))
    page_id: Mapped[str] = mapped_column(
        ForeignKey("pages.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    # Legacy compatibility; canonical links live in page_version_assets.
    source_asset_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    renderer: Mapped[str] = mapped_column(String(80), nullable=False, default="dossier-page-v1")
    model: Mapped[str] = mapped_column(String(120), nullable=False, default="mock-page-v1")
    origin: Mapped[str] = mapped_column(String(16), nullable=False, default="generated")
    # Immutable provenance: no FK by design; may become dangling after Dossier deletion.
    origin_dossier_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    base_version_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "origin IN ('generated','manual','mixed')",
            name="ck_page_versions_origin",
        ),
        UniqueConstraint("id", "page_id", name="uq_page_versions_id_page"),
        UniqueConstraint("page_id", "version", name="uq_page_versions_page_version"),
        # Base version must belong to the same Page; NULL for the first version.
        ForeignKeyConstraint(
            ["base_version_id", "page_id"],
            ["page_versions.id", "page_versions.page_id"],
            name="fk_page_versions_base_same_page",
            ondelete="RESTRICT",
        ),
        Index("ix_page_versions_page_created", "page_id", "created_at"),
    )


class PageVersionAsset(Base):
    """Ordered source Asset references for one immutable PageVersion."""

    __tablename__ = "page_version_assets"

    page_version_id: Mapped[str] = mapped_column(
        ForeignKey("page_versions.id", ondelete="RESTRICT"), primary_key=True
    )
    asset_id: Mapped[str] = mapped_column(
        ForeignKey("knowledge_assets.id", ondelete="RESTRICT"), primary_key=True
    )
    role: Mapped[str] = mapped_column(String(32), primary_key=True, default="source")
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    __table_args__ = (
        Index("ix_page_version_assets_asset", "asset_id"),
        Index("ix_page_version_assets_version", "page_version_id", "position"),
    )
