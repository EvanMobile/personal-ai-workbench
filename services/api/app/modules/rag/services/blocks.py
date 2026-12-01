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
from app.modules.rag.models import (
    RagDocument,
    RagDocumentBlock,
    RagDocumentPage,
    RagDocumentSet,
)
from app.modules.rag.parser_contracts import ParsedBlock
from app.modules.rag.schemas import BlockDTO, BlockList, block_dto
from app.modules.rag.services import require_clean_session


def _pagination(limit: int, offset: int) -> None:
    if not 1 <= limit <= 200:
        raise PaginationInvalid("limit must be between 1 and 200")
    if offset < 0:
        raise PaginationInvalid("offset must be non-negative")


def _validate_ordinal_continuity(
    models: Sequence[RagDocumentBlock],
    existing_blocks: Sequence[RagDocumentBlock],
) -> None:
    """Validate Document-global ordinal continuity for a write batch.

    The batch may be the initial ``1..N`` write or a legitimate append.  A
    batch that overlaps existing ordinals is allowed through to the database
    unique constraint so callers testing/handling real ``IntegrityError`` keep
    that path; a gap or an out-of-order append is rejected before writing.
    """
    batch_ordinals = sorted(model.ordinal for model in models)
    if len(set(batch_ordinals)) != len(batch_ordinals):
        raise BlockOffsetInvalid("duplicate block ordinal in payload")
    for previous, current in zip(batch_ordinals, batch_ordinals[1:]):
        if current != previous + 1:
            raise BlockOffsetInvalid(
                "block ordinals within a batch must be consecutive"
            )

    existing_ordinals = sorted(block.ordinal for block in existing_blocks)
    overlaps_existing = False
    if existing_ordinals:
        if existing_ordinals != list(range(1, existing_ordinals[-1] + 1)):
            raise BlockOffsetInvalid(
                "existing block ordinals are not a contiguous 1..N sequence"
            )
        existing_set = set(existing_ordinals)
        overlaps_existing = any(
            ordinal in existing_set for ordinal in batch_ordinals
        )
        if not overlaps_existing:
            expected_start = existing_ordinals[-1] + 1
            if batch_ordinals[0] != expected_start:
                raise BlockOffsetInvalid(
                    "append batch must start at the next document ordinal "
                    f"{expected_start}"
                )
    elif batch_ordinals[0] != 1:
        raise BlockOffsetInvalid("first block batch must start at ordinal 1")

    # Existing Block order is always validated independently.
    previous_existing_start = -1
    for block in existing_blocks:
        if block.char_start < previous_existing_start:
            raise BlockOffsetInvalid(
                "existing block ordinal order does not follow canonical_text order"
            )
        previous_existing_start = block.char_start

    # Batch-internal canonical order is always validated independently.
    ordered = sorted(models, key=lambda model: model.ordinal)
    previous_batch_start = -1
    for model in ordered:
        if model.char_start < previous_batch_start:
            raise BlockOffsetInvalid(
                "block ordinal order must follow canonical_text order"
            )
        previous_batch_start = model.char_start

    # Cross-boundary order applies only to a non-overlapping append.  When the
    # batch overlaps existing ordinals, the database unique constraint must be
    # the conflict path, not an application-level BlockOffsetInvalid.
    if existing_blocks and not overlaps_existing:
        if ordered[0].char_start < existing_blocks[-1].char_start:
            raise BlockOffsetInvalid(
                "block ordinal order must follow canonical_text order"
            )


def _validate_page_links(
    session: Session, document: RagDocument, models: Sequence[RagDocumentBlock]
) -> None:
    if document.page_count is None:
        if any(model.page_no is not None for model in models):
            raise BlockOffsetInvalid(
                "TXT/Markdown blocks must not reference a physical page"
            )
        return

    if any(model.page_no is None for model in models):
        raise BlockOffsetInvalid("PDF blocks must reference a physical page")

    page_numbers = {model.page_no for model in models if model.page_no is not None}
    pages = {
        page.page_no: page
        for page in session.scalars(
            select(RagDocumentPage).where(
                RagDocumentPage.document_id == document.id,
                RagDocumentPage.page_no.in_(page_numbers),
            )
        ).all()
    }
    for model in models:
        page = pages.get(model.page_no)
        if page is None:
            raise BlockOffsetInvalid(
                f"block ordinal {model.ordinal} references missing page "
                f"{model.page_no}"
            )
        if model.char_start < page.char_start or model.char_end > page.char_end:
            raise BlockOffsetInvalid(
                f"block ordinal {model.ordinal} is outside page {page.page_no} "
                "char range"
            )


class DocumentBlockService:
    @staticmethod
    def bulk_create(
        session: Session,
        *,
        document_id: str,
        blocks: Sequence[ParsedBlock],
        commit: bool = True,
    ) -> tuple[BlockDTO, ...]:
        """Persist a block batch.

        ``commit=False`` inserts the batch inside a SAVEPOINT and only flushes;
        the shared-UoW caller owns COMMIT/ROLLBACK and the outer transaction is
        never committed or rolled back here.
        """
        if commit:
            require_clean_session(session)
        # The parent Document row serializes concurrent Block appends for the
        # same Document.  The lock is held in the caller's transaction for
        # commit=False and is released by the caller's COMMIT/ROLLBACK.
        document = session.scalar(
            select(RagDocument)
            .where(RagDocument.id == document_id)
            .with_for_update()
        )
        if document is None:
            raise DocumentNotFound(document_id)
        document_set = session.get(RagDocumentSet, document.document_set_id)
        if document_set is None:
            raise DocumentSetNotFound(document.document_set_id)
        if document_set.status != "building":
            raise DocumentSetClosed(
                f"DocumentSet {document.document_set_id} is not accepting content"
            )

        existing_blocks = tuple(
            session.scalars(
                select(RagDocumentBlock)
                .where(RagDocumentBlock.document_id == document.id)
                .order_by(RagDocumentBlock.ordinal.asc())
            ).all()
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
        _validate_ordinal_continuity(models, existing_blocks)
        _validate_page_links(session, document, models)
        if commit:
            session.add_all(models)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                raise
        else:
            with session.begin_nested():
                session.add_all(models)
                session.flush()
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
