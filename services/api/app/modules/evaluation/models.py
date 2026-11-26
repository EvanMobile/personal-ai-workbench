"""M06 RAG Lab experiment organization models."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.core.utils import new_id, utcnow


class RagDossier(Base):
    """A RAG Lab experiment dossier.

    This is deliberately separate from the M02 Personal Knowledge ``dossiers``
    table. It owns no execution or dataset rows; stage state is derived.
    """

    __tablename__ = "rag_dossiers"

    id: Mapped[str] = mapped_column(
        String(64), primary_key=True, default=lambda: new_id("rdos")
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('active', 'archived')",
            name="ck_rag_dossiers_status",
        ),
        Index("ix_rag_dossiers_status_updated", "status", "updated_at"),
    )


class RagDossierDataset(Base):
    """M06 association between a Dossier and an independent M03 Dataset.

    The Dataset is owned by M03 and is not a child of the Dossier.  Deleting a
    Dossier removes only this association; deleting a Dataset is restricted
    while it is still attached to any Dossier.
    """

    __tablename__ = "rag_dossier_datasets"

    dossier_id: Mapped[str] = mapped_column(
        ForeignKey("rag_dossiers.id", ondelete="CASCADE"), primary_key=True
    )
    dataset_id: Mapped[str] = mapped_column(
        ForeignKey("rag_datasets.id", ondelete="RESTRICT"), primary_key=True
    )
    added_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (Index("ix_rag_dossier_datasets_dataset", "dataset_id"),)
