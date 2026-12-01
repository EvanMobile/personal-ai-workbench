"""M03 physical Page bulk persistence and reads.

``rag_document_pages`` stores physical PDF pages only.  TXT/Markdown logical
document pages never create rows here and their Blocks keep ``page_no=None``.
"""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.rag.errors import (
    DocumentNotFound,
    DocumentSetClosed,
    DocumentSetNotFound,
    PaginationInvalid,
)
from app.modules.rag.models import (
    PAGE_PARSE_STATUSES,
    PAGE_ROTATIONS,
    RagDocument,
    RagDocumentPage,
    RagDocumentSet,
)
from app.modules.rag.schemas import PageCreate, PageDTO, PageList, page_dto
from app.modules.rag.services import require_clean_session


def _pagination(limit: int, offset: int) -> None:
    if not 1 <= limit <= 200:
        raise PaginationInvalid("limit must be between 1 and 200")
    if offset < 0:
        raise PaginationInvalid("offset must be non-negative")


def _validate_page_values(page: PageCreate) -> None:
    """Re-check the invariants mirrored by PageCreate and DB CHECKs."""
    if page.page_no < 1:
        raise ValueError("page_no must be >= 1")
    if page.rotation not in PAGE_ROTATIONS:
        raise ValueError(
            f"rotation must be one of {PAGE_ROTATIONS}, got {page.rotation}"
        )
    if page.char_start < 0:
        raise ValueError("page char_start must be >= 0")
    if page.char_end < page.char_start:
        raise ValueError("page char_end must be >= char_start")
    if page.parse_status not in PAGE_PARSE_STATUSES:
        raise ValueError(f"unsupported parse_status: {page.parse_status}")
    if not isinstance(page.warnings, list):
        raise ValueError("page warnings must be a list")
    if not isinstance(page.metadata, dict):
        raise ValueError("page metadata must be a dict")
    if page.width_pt is not None and page.width_pt < 0:
        raise ValueError("width_pt must be >= 0 when present")
    if page.height_pt is not None and page.height_pt < 0:
        raise ValueError("height_pt must be >= 0 when present")


def _build_models(
    document: RagDocument, pages: Sequence[PageCreate]
) -> list[RagDocumentPage]:
    if document.page_count is None:
        raise ValueError(
            "document has no physical page count; TXT/Markdown logical pages "
            "must not create rag_document_pages rows"
        )

    seen_page_numbers: set[int] = set()
    models: list[RagDocumentPage] = []
    for page in pages:
        _validate_page_values(page)
        if page.page_no in seen_page_numbers:
            raise ValueError(f"duplicate page_no in payload: {page.page_no}")
        seen_page_numbers.add(page.page_no)
        if page.char_end > document.char_count:
            raise ValueError(
                f"page {page.page_no} char_end exceeds document.char_count"
            )
        models.append(
            RagDocumentPage(
                document_id=document.id,
                page_no=page.page_no,
                printed_page_label=page.printed_page_label,
                width_pt=page.width_pt,
                height_pt=page.height_pt,
                rotation=page.rotation,
                char_start=page.char_start,
                char_end=page.char_end,
                parse_status=page.parse_status,
                warnings=list(page.warnings),
                metadata_json=dict(page.metadata),
            )
        )

    expected_page_numbers = set(range(1, document.page_count + 1))
    if seen_page_numbers != expected_page_numbers:
        raise ValueError(
            "physical pages must cover exactly 1..document.page_count; "
            f"expected {sorted(expected_page_numbers)}, "
            f"got {sorted(seen_page_numbers)}"
        )

    ordered = sorted(models, key=lambda page: page.page_no)
    if ordered:
        if ordered[0].char_start != 0:
            raise ValueError("first physical page char_start must be 0")
        previous_end: int | None = None
        for page in ordered:
            if page.parse_status in {"empty", "no_text_layer", "failed"}:
                if page.char_start != page.char_end:
                    raise ValueError(
                        f"page {page.page_no} status {page.parse_status!r} "
                        "must have a zero-length char range"
                    )
            if previous_end is not None:
                if page.char_start < previous_end:
                    raise ValueError("physical page char ranges must not overlap")
                gap = document.text[previous_end : page.char_start]
                if gap != "\n":
                    raise ValueError(
                        "PDF page separator must be exactly one '\\n' between "
                        f"pages {page.page_no - 1} and {page.page_no}"
                    )
            previous_end = page.char_end
        if ordered[-1].char_end != document.char_count:
            raise ValueError(
                "last physical page char_end must equal document.char_count; "
                "trailing unowned text is not allowed"
            )
    return ordered


class PageService:
    """Physical Page service.

    ``commit=True`` owns the transaction boundary like the other mutating B1
    services.  ``commit=False`` participates in a caller-owned shared Unit of
    Work and only writes inside a SAVEPOINT.
    """

    @staticmethod
    def bulk_create(
        session: Session,
        *,
        document_id: str,
        pages: Sequence[PageCreate],
        commit: bool = True,
    ) -> tuple[PageDTO, ...]:
        if commit:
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

        models = _build_models(document, pages)
        if not models:
            return ()

        if commit:
            session.add_all(models)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                raise
        else:
            # Shared UoW: never commit or roll back the caller's transaction.
            # The savepoint becomes a real transaction boundary only when the
            # caller commits the outer session.
            with session.begin_nested():
                session.add_all(models)
                session.flush()

        return tuple(page_dto(model) for model in models)

    @staticmethod
    def list(
        session: Session,
        *,
        document_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> PageList:
        _pagination(limit, offset)
        if session.get(RagDocument, document_id) is None:
            raise DocumentNotFound(document_id)
        total = int(
            session.scalar(
                select(func.count())
                .select_from(RagDocumentPage)
                .where(RagDocumentPage.document_id == document_id)
            )
            or 0
        )
        rows = tuple(
            session.scalars(
                select(RagDocumentPage)
                .where(RagDocumentPage.document_id == document_id)
                .order_by(RagDocumentPage.page_no.asc())
                .offset(offset)
                .limit(limit)
            ).all()
        )
        return PageList(
            items=tuple(page_dto(row) for row in rows),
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
                .select_from(RagDocumentPage)
                .where(RagDocumentPage.document_id == document_id)
            )
            or 0
        )
