"""B3-A2 physical Page schema, DTO, and PageService contracts.

These tests are written but not executed as part of A2: running them requires
an Owner-authorized test-database migration to the B3-A2 revision.
"""

from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import ForeignKeyConstraint, Numeric
from sqlalchemy.dialects.postgresql import JSONB

from app.modules.rag.errors import PaginationInvalid, RagTransactionConflict
from app.modules.rag.models import (
    PAGE_PARSE_STATUSES,
    PAGE_ROTATIONS,
    RagDataset,
    RagDocument,
    RagDocumentBlock,
    RagDocumentPage,
    RagDocumentSet,
    RagSource,
)
from app.modules.rag.schemas import PageCreate, PageDTO, PageList, page_dto
from app.modules.rag.services.datasets import DatasetService
from app.modules.rag.services.document_sets import DocumentSetService
from app.modules.rag.services.documents import DocumentService
from app.modules.rag.services.pages import PageService


def _id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex}"


def _source(db, dataset_id: str) -> RagSource:
    source = RagSource(
        id=_id("rsrc"),
        dataset_id=dataset_id,
        original_filename="book.pdf",
        storage_key=f"sources/{uuid4().hex}",
        media_type="application/pdf",
        size_bytes=6,
        sha256=uuid4().hex + uuid4().hex,
    )
    db.add(source)
    db.commit()
    return source


def _create_document(
    db,
    *,
    text: str = "abcdef",
    page_count: int | None = 2,
) -> RagDocument:
    dataset = DatasetService.create(db, name=f"pages-{uuid4().hex}")
    source = _source(db, dataset.id)
    document_set = DocumentSetService.create(
        db,
        dataset_id=dataset.id,
        parser_config={},
        source_set_hash=uuid4().hex + uuid4().hex,
    )
    document_dto = DocumentService.create(
        db,
        document_set_id=document_set.id,
        source_id=source.id,
        ordinal=1,
        text=text,
        page_count=page_count,
    )
    document = db.get(RagDocument, document_dto.id)
    assert document is not None
    return document


def test_document_page_table_metadata() -> None:
    table = RagDocumentPage.__table__
    assert table.name == "rag_document_pages"

    assert {column.name for column in table.columns} == {
        "id",
        "document_id",
        "page_no",
        "printed_page_label",
        "width_pt",
        "height_pt",
        "rotation",
        "char_start",
        "char_end",
        "parse_status",
        "warnings",
        "metadata",
        "created_at",
    }
    assert table.columns["metadata"].name == "metadata"
    assert isinstance(table.columns["warnings"].type, JSONB)
    assert isinstance(table.columns["metadata"].type, JSONB)
    assert isinstance(table.columns["width_pt"].type, Numeric)
    assert table.columns["width_pt"].type.precision == 10
    assert table.columns["width_pt"].type.scale == 3
    assert table.columns["rotation"].nullable is False

    constraint_names = {constraint.name for constraint in table.constraints}
    assert {
        "uq_rag_document_pages_document_page",
        "ck_rag_document_pages_page_no_positive",
        "ck_rag_document_pages_rotation",
        "ck_rag_document_pages_char_start",
        "ck_rag_document_pages_char_range",
        "ck_rag_document_pages_parse_status",
        "ck_rag_document_pages_width_nonnegative",
        "ck_rag_document_pages_height_nonnegative",
        "ck_rag_document_pages_warnings_array",
        "fk_rag_document_pages_document",
    } <= constraint_names

    document_fk = next(
        constraint
        for constraint in table.constraints
        if isinstance(constraint, ForeignKeyConstraint)
        and constraint.name == "fk_rag_document_pages_document"
    )
    assert [element.target_fullname for element in document_fk.elements] == [
        "rag_documents.id"
    ]
    assert document_fk.ondelete == "RESTRICT"


def test_block_to_page_composite_foreign_key() -> None:
    block_table = RagDocumentBlock.__table__
    composite_fk = next(
        constraint
        for constraint in block_table.constraints
        if isinstance(constraint, ForeignKeyConstraint)
        and constraint.name == "fk_rag_document_blocks_document_page"
    )
    assert [column.name for column in composite_fk.columns] == [
        "document_id",
        "page_no",
    ]
    assert [element.target_fullname for element in composite_fk.elements] == [
        "rag_document_pages.document_id",
        "rag_document_pages.page_no",
    ]
    assert composite_fk.ondelete == "RESTRICT"

    # The B1 single-column Document FK must remain in place.
    assert any(
        isinstance(constraint, ForeignKeyConstraint)
        and [element.target_fullname for element in constraint.elements]
        == ["rag_documents.id"]
        for constraint in block_table.constraints
    )


def test_parse_run_partial_unique_index_definition() -> None:
    index = next(
        item
        for item in RagDocumentSet.__table__.indexes
        if item.name == "ux_rag_document_sets_parse_run"
    )
    assert index.unique is True
    assert [column.name for column in index.columns] == ["parse_run_id"]
    where = index.dialect_options["postgresql"]["where"]
    assert str(where) == "parse_run_id IS NOT NULL"


def test_page_create_accepts_valid_input() -> None:
    page = PageCreate(
        page_no=1,
        char_start=0,
        char_end=5,
        parse_status="succeeded",
        printed_page_label="1",
        width_pt=Decimal("595.276"),
        height_pt=Decimal("841.890"),
        rotation=90,
        warnings=[{"code": "PAGE_NOTE", "message": "note"}],
        metadata={"xref": 7},
    )
    assert page.page_no == 1
    assert page.rotation in PAGE_ROTATIONS
    assert page.parse_status in PAGE_PARSE_STATUSES


@pytest.mark.parametrize(
    "overrides",
    [
        {"page_no": 0},
        {"rotation": 45},
        {"char_start": -1},
        {"char_start": 5, "char_end": 4},
        {"parse_status": "done"},
        {"warnings": {}},
        {"metadata": []},
        {"width_pt": Decimal("-1")},
        {"height_pt": Decimal("-1")},
    ],
)
def test_page_create_rejects_invalid_input(overrides: dict) -> None:
    payload = {
        "page_no": 1,
        "char_start": 0,
        "char_end": 5,
        "parse_status": "succeeded",
    }
    payload.update(overrides)
    with pytest.raises(ValueError):
        PageCreate(**payload)


def _page(page_no: int, char_start: int, char_end: int, **kwargs) -> PageCreate:
    return PageCreate(
        page_no=page_no,
        char_start=char_start,
        char_end=char_end,
        parse_status=kwargs.pop("parse_status", "succeeded"),
        **kwargs,
    )


def test_pdf_contiguous_pages_are_accepted(db) -> None:
    # "abc\ndef": page 1 [0,3), document separator at [3,4), page 2 [4,7).
    document = _create_document(db, text="abc\ndef", page_count=2)
    pages = PageService.bulk_create(
        db,
        document_id=document.id,
        pages=[
            _page(
                1,
                0,
                3,
                width_pt=Decimal("595.276"),
                warnings=[{"code": "PAGE_SEPARATOR"}],
                metadata={"xref": 1},
            ),
            _page(2, 4, 7),
        ],
    )
    assert isinstance(pages, tuple)
    assert [page.page_no for page in pages] == [1, 2]
    assert isinstance(pages[0], PageDTO)
    assert pages[0].width_pt == Decimal("595.276")
    assert pages[0].warnings == [{"code": "PAGE_SEPARATOR"}]
    assert pages[0].metadata == {"xref": 1}
    assert pages[1].parse_status == "succeeded"

    assert PageService.count(db, document_id=document.id) == 2
    listing = PageService.list(db, document_id=document.id)
    assert isinstance(listing, PageList)
    assert listing.total == 2
    assert [page.page_no for page in listing.items] == [1, 2]


def test_empty_page_after_separator_is_accepted(db) -> None:
    # "abc\n": page 1 [0,3), separator [3,4), empty page 2 [4,4).
    document = _create_document(db, text="abc\n", page_count=2)
    pages = PageService.bulk_create(
        db,
        document_id=document.id,
        pages=[
            _page(1, 0, 3),
            _page(2, 4, 4, parse_status="empty"),
        ],
    )
    assert [page.page_no for page in pages] == [1, 2]
    assert pages[1].parse_status == "empty"


def test_multiple_unowned_characters_between_pages_are_rejected(db) -> None:
    document = _create_document(db, text="abcxxdef", page_count=2)
    with pytest.raises(ValueError):
        PageService.bulk_create(
            db,
            document_id=document.id,
            pages=[_page(1, 0, 3), _page(2, 5, 8)],
        )
    assert PageService.count(db, document_id=document.id) == 0


def test_document_trailing_gap_is_rejected(db) -> None:
    document = _create_document(db, text="abc\n", page_count=1)
    with pytest.raises(ValueError):
        PageService.bulk_create(
            db,
            document_id=document.id,
            pages=[_page(1, 0, 3)],
        )
    assert PageService.count(db, document_id=document.id) == 0


def test_page_service_rejects_negative_dimensions_without_dto_validation(db) -> None:
    document = _create_document(db, text="abc", page_count=1)
    raw_page = SimpleNamespace(
        page_no=1,
        char_start=0,
        char_end=3,
        parse_status="succeeded",
        printed_page_label=None,
        width_pt=Decimal("-1"),
        height_pt=None,
        rotation=0,
        warnings=[],
        metadata={},
    )
    with pytest.raises(ValueError):
        PageService.bulk_create(
            db,
            document_id=document.id,
            pages=[raw_page],
        )
    assert PageService.count(db, document_id=document.id) == 0


def test_adjacent_pages_without_separator_are_rejected(db) -> None:
    document = _create_document(db, text="abcdef", page_count=2)
    with pytest.raises(ValueError):
        PageService.bulk_create(
            db,
            document_id=document.id,
            pages=[_page(1, 0, 3), _page(2, 3, 6)],
        )
    assert PageService.count(db, document_id=document.id) == 0


def test_non_newline_separator_is_rejected(db) -> None:
    document = _create_document(db, text="abcXdef", page_count=2)
    with pytest.raises(ValueError):
        PageService.bulk_create(
            db,
            document_id=document.id,
            pages=[_page(1, 0, 3), _page(2, 4, 7)],
        )
    assert PageService.count(db, document_id=document.id) == 0


def test_page_numbers_must_not_skip(db) -> None:
    document = _create_document(db, text="abc\ndef\nghi", page_count=3)
    with pytest.raises(ValueError):
        PageService.bulk_create(
            db,
            document_id=document.id,
            pages=[_page(1, 0, 3), _page(3, 8, 11)],
        )
    assert PageService.count(db, document_id=document.id) == 0


def test_page_numbers_must_include_first_page(db) -> None:
    document = _create_document(db, text="abc\ndef", page_count=2)
    with pytest.raises(ValueError):
        PageService.bulk_create(
            db,
            document_id=document.id,
            pages=[_page(2, 4, 7)],
        )
    assert PageService.count(db, document_id=document.id) == 0


def test_last_page_must_cover_document_end(db) -> None:
    document = _create_document(db, text="abc", page_count=1)
    pages = PageService.bulk_create(
        db,
        document_id=document.id,
        pages=[_page(1, 0, 3)],
    )
    assert [page.page_no for page in pages] == [1]
    assert PageService.count(db, document_id=document.id) == 1


def test_first_page_must_start_at_zero(db) -> None:
    document = _create_document(db, text="abcdef", page_count=1)
    with pytest.raises(ValueError):
        PageService.bulk_create(
            db,
            document_id=document.id,
            pages=[_page(1, 1, 6)],
        )
    assert PageService.count(db, document_id=document.id) == 0


def test_page_ranges_must_not_overlap(db) -> None:
    document = _create_document(db, text="abcdef", page_count=2)
    with pytest.raises(ValueError):
        PageService.bulk_create(
            db,
            document_id=document.id,
            pages=[_page(1, 0, 4), _page(2, 3, 6)],
        )
    assert PageService.count(db, document_id=document.id) == 0


def test_empty_status_requires_zero_length(db) -> None:
    document = _create_document(db, text="abcdef", page_count=1)
    with pytest.raises(ValueError):
        PageService.bulk_create(
            db,
            document_id=document.id,
            pages=[_page(1, 0, 6, parse_status="empty")],
        )
    assert PageService.count(db, document_id=document.id) == 0


def test_document_without_physical_pages_is_rejected(db) -> None:
    document = _create_document(db, text="hello", page_count=None)
    with pytest.raises(ValueError):
        PageService.bulk_create(
            db,
            document_id=document.id,
            pages=[_page(1, 0, 5)],
        )
    assert PageService.count(db, document_id=document.id) == 0


def test_duplicate_page_no_is_rejected(db) -> None:
    document = _create_document(db, text="abcdef", page_count=2)
    with pytest.raises(ValueError):
        PageService.bulk_create(
            db,
            document_id=document.id,
            pages=[_page(1, 0, 3), _page(1, 4, 6)],
        )
    assert PageService.count(db, document_id=document.id) == 0


def test_page_char_range_must_stay_inside_document(db) -> None:
    document = _create_document(db, text="abcdef", page_count=1)
    with pytest.raises(ValueError):
        PageService.bulk_create(
            db,
            document_id=document.id,
            pages=[_page(1, 0, 7)],
        )
    assert PageService.count(db, document_id=document.id) == 0


def test_pages_must_cover_exact_page_count(db) -> None:
    document = _create_document(db, text="abcdef", page_count=2)
    with pytest.raises(ValueError):
        PageService.bulk_create(
            db,
            document_id=document.id,
            pages=[_page(1, 0, 3)],
        )
    assert PageService.count(db, document_id=document.id) == 0


def test_commit_false_uses_caller_transaction(db) -> None:
    document = _create_document(db, text="abc", page_count=1)
    PageService.bulk_create(
        db,
        document_id=document.id,
        pages=[_page(1, 0, 3)],
        commit=False,
    )
    assert PageService.count(db, document_id=document.id) == 1

    db.rollback()
    assert PageService.count(db, document_id=document.id) == 0


def test_commit_true_rejects_unrelated_pending_changes(db) -> None:
    document = _create_document(db, text="abc", page_count=1)
    pending = RagDataset(id=_id("rdst"), name="pending")
    db.add(pending)
    with pytest.raises(RagTransactionConflict):
        PageService.bulk_create(
            db,
            document_id=document.id,
            pages=[_page(1, 0, 3)],
        )
    db.rollback()


def test_page_list_pagination_validation(db) -> None:
    document = _create_document(db, text="abc", page_count=1)
    with pytest.raises(PaginationInvalid):
        PageService.list(db, document_id=document.id, limit=0)
    with pytest.raises(PaginationInvalid):
        PageService.list(db, document_id=document.id, offset=-1)


def test_page_dto_maps_model() -> None:
    model = RagDocumentPage(
        id="rdpg_test",
        document_id="rdoc_test",
        page_no=1,
        char_start=0,
        char_end=5,
        parse_status="succeeded",
        warnings=[],
        metadata_json={"xref": 1},
    )
    # Defaults are applied at flush time in real use; set them explicitly for
    # this pure mapping test.
    from datetime import datetime, timezone

    model.created_at = datetime.now(timezone.utc)
    dto = page_dto(model)
    assert dto.id == "rdpg_test"
    assert dto.metadata == {"xref": 1}
    assert dto.warnings == []
