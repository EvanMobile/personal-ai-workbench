"""M03 DocumentBlock bulk persistence and reads."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.rag.errors import (
    BlockOffsetInvalid,
    DocumentNotFound,
    DocumentSetClosed,
    DocumentSetNotFound,
    PaginationInvalid,
)
from app.modules.rag.models import RagDocument, RagDocumentBlock, RagDocumentSet
from app.modules.rag.parser_contracts import ParsedBlock
from app.modules.rag.schemas import BlockDTO, BlockList, block_dto
from app.modules.rag.services import require_clean_session


def _pagination(limit: int, offset: int) -> None:
    if not 1 <= limit <= 200:
        raise PaginationInvalid("limit must be between 1 and 200")
    if offset < 0:
        raise PaginationInvalid("offset must be non-negative")


class DocumentBlockService:
    @staticmethod
    def bulk_create(
        session: Session,
        *,
        document_id: str,
        blocks: Sequence[ParsedBlock],
    ) -> tuple[BlockDTO, ...]:
        require_clean_session(session)
        document = session.get(RagDocument, document_id)
        if document is None:
            raise DocumentNotFound(document_id)
        document_set = session.get(RagDocumentSet, document.document_set_id)
        if document_set is None:
            raise DocumentSetNotFound(document.document_set_id)
        if document_set.status != "building":
            raise DocumentSetClosed(
                f"DocumentSet {document.document_set_id} is not accepting content"
            )

        seen_ordinals: set[int] = set()
        models: list[RagDocumentBlock] = []
        for block in blocks:
            if block.ordinal in seen_ordinals:
                raise BlockOffsetInvalid(
                    f"duplicate block ordinal in payload: {block.ordinal}"
                )
            seen_ordinals.add(block.ordinal)
            if block.char_start < 0:
                raise BlockOffsetInvalid("char_start must be >= 0")
            if block.char_end < block.char_start:
                raise BlockOffsetInvalid("char_end must be >= char_start")
            if block.char_end > document.char_count:
                raise BlockOffsetInvalid("char_end exceeds document.char_count")
            if document.text[block.char_start : block.char_end] != block.text:
                raise BlockOffsetInvalid(
                    f"block ordinal {block.ordinal} text does not match document offset"
                )
            models.append(
                RagDocumentBlock(
                    document_id=document.id,
                    ordinal=block.ordinal,
                    block_type=block.block_type,
                    text=block.text,
                    page_no=block.page_no,
                    char_start=block.char_start,
                    char_end=block.char_end,
                    heading_path=list(block.heading_path),
                    bbox=list(block.bbox) if block.bbox is not None else None,
                    metadata_json=dict(block.metadata),
                )
            )

        if not models:
            return ()
        session.add_all(models)
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
            raise
        return tuple(block_dto(model) for model in models)

    @staticmethod
    def list(
        session: Session,
        *,
        document_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> BlockList:
        _pagination(limit, offset)
        if session.get(RagDocument, document_id) is None:
            raise DocumentNotFound(document_id)
        total = int(
            session.scalar(
                select(func.count())
                .select_from(RagDocumentBlock)
                .where(RagDocumentBlock.document_id == document_id)
            )
            or 0
        )
        rows = tuple(
            session.scalars(
                select(RagDocumentBlock)
                .where(RagDocumentBlock.document_id == document_id)
                .order_by(RagDocumentBlock.ordinal.asc())
                .offset(offset)
                .limit(limit)
            ).all()
        )
        return BlockList(
            items=tuple(block_dto(row) for row in rows),
            total=total,
            limit=limit,
            offset=offset,
        )

    @staticmethod
    def count(session: Session, *, document_id: str) -> int:
        if session.get(RagDocument, document_id) is None:
            raise DocumentNotFound(document_id)
        return int(
            session.scalar(
                select(func.count())
                .select_from(RagDocumentBlock)
                .where(RagDocumentBlock.document_id == document_id)
            )
            or 0
        )
