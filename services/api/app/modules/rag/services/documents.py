"""M03 Document service; document content is written only into building sets."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.rag.errors import (
    DatasetNotFound,
    DocumentNotFound,
    DocumentSetClosed,
    DocumentSetNotFound,
    DuplicateSourceDocument,
)
from app.modules.rag.models import RagDocument, RagDocumentSet, RagSource
from app.modules.rag.schemas import DocumentDTO, document_dto
from app.modules.rag.services import require_clean_session

_DOCUMENT_SET_SOURCE_UNIQUE = "uq_rag_documents_document_set_source"


def _is_duplicate_source_document_error(exc: IntegrityError) -> bool:
    diagnostic = getattr(exc.orig, "diag", None)
    return getattr(diagnostic, "constraint_name", None) == _DOCUMENT_SET_SOURCE_UNIQUE


class DocumentService:
    @staticmethod
    def create(
        session: Session,
        *,
        document_set_id: str,
        source_id: str,
        ordinal: int,
        text: str,
        title: str | None = None,
        page_count: int | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> DocumentDTO:
        require_clean_session(session)
        if ordinal < 1:
            raise ValueError("document ordinal must be >= 1")
        document_set = session.get(RagDocumentSet, document_set_id)
        if document_set is None:
            raise DocumentSetNotFound(document_set_id)
        if document_set.status != "building":
            raise DocumentSetClosed(
                f"DocumentSet {document_set_id} is not accepting content"
            )
        source = session.get(RagSource, source_id)
        if source is None:
            raise ValueError("source not found")
        if source.dataset_id != document_set.dataset_id:
            raise DatasetNotFound(document_set.dataset_id)

        existing = session.scalar(
            select(RagDocument.id).where(
                RagDocument.document_set_id == document_set_id,
                RagDocument.source_id == source_id,
            )
        )
        if existing is not None:
            raise DuplicateSourceDocument(source_id)

        document = RagDocument(
            document_set_id=document_set_id,
            dataset_id=document_set.dataset_id,
            source_id=source_id,
            ordinal=ordinal,
            title=title,
            text=text,
            char_count=len(text),
            page_count=page_count,
            metadata_json=dict(metadata or {}),
        )
        session.add(document)
        try:
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            if _is_duplicate_source_document_error(exc):
                raise DuplicateSourceDocument(source_id) from exc
            raise
        session.refresh(document)
        return document_dto(document)

    @staticmethod
    def get(session: Session, document_id: str) -> DocumentDTO:
        document = session.get(RagDocument, document_id)
        if document is None:
            raise DocumentNotFound(document_id)
        return document_dto(document)
