"""Dossier models: user-defined topic collections of published cards."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.core.utils import new_id, utcnow


class Dossier(Base):
    __tablename__ = "dossiers"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("dos"))
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class DossierAsset(Base):
    __tablename__ = "dossier_assets"

    dossier_id: Mapped[str] = mapped_column(
        ForeignKey("dossiers.id", ondelete="CASCADE"), primary_key=True
    )
    asset_id: Mapped[str] = mapped_column(
        ForeignKey("knowledge_assets.id", ondelete="CASCADE"), primary_key=True
    )
    added_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class DossierResource(Base):
    """Typed membership of an independent resource in a Dossier.

    Dossier deletion removes memberships only; resource rows are protected by
    RESTRICT and must be detached before deletion.
    """

    __tablename__ = "dossier_resources"

    id: Mapped[str] = mapped_column(
        String(64), primary_key=True, default=lambda: new_id("dr_")
    )
    dossier_id: Mapped[str] = mapped_column(
        ForeignKey("dossiers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    resource_kind: Mapped[str] = mapped_column(String(24), nullable=False)
    asset_id: Mapped[str | None] = mapped_column(
        ForeignKey("knowledge_assets.id", ondelete="RESTRICT"), nullable=True
    )
    page_id: Mapped[str | None] = mapped_column(
        ForeignKey("pages.id", ondelete="RESTRICT"), nullable=True
    )
    raw_content_id: Mapped[str | None] = mapped_column(
        ForeignKey("raw_contents.id", ondelete="RESTRICT"), nullable=True
    )
    artifact_id: Mapped[str | None] = mapped_column(
        ForeignKey("artifacts.id", ondelete="RESTRICT"), nullable=True
    )
    role: Mapped[str | None] = mapped_column(String(32), nullable=True)
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    added_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "resource_kind IN ('card','page','raw_content','artifact')",
            name="ck_dossier_resources_kind",
        ),
        CheckConstraint(
            "num_nonnulls(asset_id, page_id, raw_content_id, artifact_id) = 1",
            name="ck_dossier_resources_exactly_one",
        ),
        CheckConstraint(
            "(resource_kind = 'card' AND asset_id IS NOT NULL) OR "
            "(resource_kind = 'page' AND page_id IS NOT NULL) OR "
            "(resource_kind = 'raw_content' AND raw_content_id IS NOT NULL) OR "
            "(resource_kind = 'artifact' AND artifact_id IS NOT NULL)",
            name="ck_dossier_resources_kind_match",
        ),
        Index("ix_dossier_resources_order", "dossier_id", "position", "added_at"),
        Index(
            "uq_dossier_resources_card",
            "dossier_id",
            "asset_id",
            unique=True,
            postgresql_where=text("asset_id IS NOT NULL"),
        ),
        Index(
            "uq_dossier_resources_page",
            "dossier_id",
            "page_id",
            unique=True,
            postgresql_where=text("page_id IS NOT NULL"),
        ),
        Index(
            "uq_dossier_resources_raw",
            "dossier_id",
            "raw_content_id",
            unique=True,
            postgresql_where=text("raw_content_id IS NOT NULL"),
        ),
        Index(
            "uq_dossier_resources_artifact",
            "dossier_id",
            "artifact_id",
            unique=True,
            postgresql_where=text("artifact_id IS NOT NULL"),
        ),
        Index(
            "ix_dossier_resources_page",
            "page_id",
            postgresql_where=text("page_id IS NOT NULL"),
        ),
        Index(
            "ix_dossier_resources_artifact",
            "artifact_id",
            postgresql_where=text("artifact_id IS NOT NULL"),
        ),
    )
