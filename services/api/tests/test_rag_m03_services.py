"""M03 B1 service and lifecycle contracts using real PostgreSQL."""

from __future__ import annotations

from uuid import uuid4

import pytest

from app.modules.rag.errors import (
    BlockOffsetInvalid,
    DocumentSetClosed,
    DocumentSetStatusInvalid,
    DuplicateSourceDocument,
    PaginationInvalid,
)
from app.modules.rag.models import RagSource
from app.modules.rag.parser_contracts import ParsedBlock
from app.modules.rag.schemas import PageCreate
from app.modules.rag.services.blocks import DocumentBlockService
from app.modules.rag.services.datasets import DatasetService
from app.modules.rag.services.document_sets import DocumentSetService
from app.modules.rag.services.documents import DocumentService
from app.modules.rag.services.pages import PageService


def _id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex}"


def _source(db, dataset_id: str, *, name: str = "book.txt", sha: str | None = None):
    source = RagSource(
        id=_id("rsrc"),
        dataset_id=dataset_id,
        original_filename=name,
        storage_key=f"sources/{uuid4().hex}",
        media_type="text/plain",
        size_bytes=6,
        sha256=sha or uuid4().hex + uuid4().hex,
    )
    db.add(source)
    db.commit()
    return source


def _document_set(db, dataset_id: str, *, source_set_hash: str | None = None):
    return DocumentSetService.create(
        db,
        dataset_id=dataset_id,
        parser_config={"kind": "fixture"},
        source_set_hash=source_set_hash or uuid4().hex + uuid4().hex,
        parser_id="fixture",
        parser_version="1",
    )


def test_dataset_create_get_list_pagination(db) -> None:
    first = DatasetService.create(db, name="  first  ", description="one")
    second = DatasetService.create(db, name="second")
    assert first.name == "first"
    assert DatasetService.get(db, first.id).name == "first"
    assert DatasetService.get(db, _id("missing")) is None

    page = DatasetService.list(db, limit=1, offset=0)
    assert page.total == 2
    assert len(page.items) == 1
    assert page.items[0].id in {first.id, second.id}
    with pytest.raises(PaginationInvalid):
        DatasetService.list(db, limit=0, offset=0)


def test_document_set_create_and_lifecycle_identity(db) -> None:
    dataset = DatasetService.create(db, name="lifecycle")
    document_set = _document_set(db, dataset.id)
    assert document_set.status == "building"
    assert document_set.parser_config == {"kind": "fixture"}

    updated = DocumentSetService.mark_status(
        db,
        document_set.id,
        status="ready",
        source_count=1,
        document_count=1,
        block_count=2,
        failed_source_count=0,
    )
    assert updated.status == "ready"
    assert updated.block_count == 2
    assert updated.parser_config == {"kind": "fixture"}
    assert updated.config_hash == document_set.config_hash
    assert updated.source_set_hash == document_set.source_set_hash

    with pytest.raises(DocumentSetStatusInvalid):
        DocumentSetService.mark_status(db, document_set.id, status="building")


def test_document_set_reparse_keeps_old_set(db) -> None:
    dataset = DatasetService.create(db, name="reparse")
    old = _document_set(db, dataset.id, source_set_hash="a" * 64)
    DocumentSetService.mark_status(db, old.id, status="ready")
    new = _document_set(db, dataset.id, source_set_hash="a" * 64)
    assert new.id != old.id
    assert new.supersedes_document_set_id is None
    assert DocumentSetService.get(db, old.id).status == "ready"
    assert DocumentSetService.get(db, new.id).status == "building"


def test_document_and_block_create_block_offset_and_order(db) -> None:
    dataset = DatasetService.create(db, name="blocks")
    source = _source(db, dataset.id)
    document_set = _document_set(db, dataset.id)
    document = DocumentService.create(
        db,
        document_set_id=document_set.id,
        source_id=source.id,
        ordinal=1,
        text="abcdef",
        title="doc",
        page_count=1,
    )
    assert document.char_count == 6

    PageService.bulk_create(
        db,
        document_id=document.id,
        pages=[
            PageCreate(
                page_no=1,
                char_start=0,
                char_end=6,
                parse_status="succeeded",
            )
        ],
    )

    blocks = DocumentBlockService.bulk_create(
        db,
        document_id=document.id,
        blocks=[
            ParsedBlock(
                ordinal=2,
                block_type="text",
                text="ef",
                page_no=1,
                char_start=4,
                char_end=6,
            ),
            ParsedBlock(
                ordinal=1,
                block_type="text",
                text="abcd",
                page_no=1,
                char_start=0,
                char_end=4,
            ),
        ],
    )
    assert [block.ordinal for block in blocks] == [2, 1]
    page = DocumentBlockService.list(db, document_id=document.id)
    assert [block.ordinal for block in page.items] == [1, 2]
    assert DocumentBlockService.count(db, document_id=document.id) == 2


def test_block_ordinals_must_be_global_contiguous(db) -> None:
    dataset = DatasetService.create(db, name="block-ordinals")
    source = _source(db, dataset.id)
    document_set = _document_set(db, dataset.id)
    document = DocumentService.create(
        db,
        document_set_id=document_set.id,
        source_id=source.id,
        ordinal=1,
        text="abcdef",
    )

    blocks = DocumentBlockService.bulk_create(
        db,
        document_id=document.id,
        blocks=[
            ParsedBlock(
                ordinal=1,
                block_type="text",
                text="ab",
                page_no=None,
                char_start=0,
                char_end=2,
            ),
            ParsedBlock(
                ordinal=2,
                block_type="text",
                text="cd",
                page_no=None,
                char_start=2,
                char_end=4,
            ),
            ParsedBlock(
                ordinal=3,
                block_type="text",
                text="ef",
                page_no=None,
                char_start=4,
                char_end=6,
            ),
        ],
    )
    assert [block.ordinal for block in blocks] == [1, 2, 3]
    assert DocumentBlockService.count(db, document_id=document.id) == 3


def test_block_ordinal_gap_is_rejected_without_partial_write(db) -> None:
    dataset = DatasetService.create(db, name="block-ordinal-gap")
    source = _source(db, dataset.id)
    document_set = _document_set(db, dataset.id)
    document = DocumentService.create(
        db,
        document_set_id=document_set.id,
        source_id=source.id,
        ordinal=1,
        text="abcdef",
    )

    with pytest.raises(BlockOffsetInvalid):
        DocumentBlockService.bulk_create(
            db,
            document_id=document.id,
            blocks=[
                ParsedBlock(
                    ordinal=1,
                    block_type="text",
                    text="ab",
                    page_no=None,
                    char_start=0,
                    char_end=2,
                ),
                ParsedBlock(
                    ordinal=3,
                    block_type="text",
                    text="ef",
                    page_no=None,
                    char_start=4,
                    char_end=6,
                ),
            ],
        )
    assert DocumentBlockService.count(db, document_id=document.id) == 0


def test_block_ordinal_must_start_at_one(db) -> None:
    dataset = DatasetService.create(db, name="block-ordinal-start")
    source = _source(db, dataset.id)
    document_set = _document_set(db, dataset.id)
    document = DocumentService.create(
        db,
        document_set_id=document_set.id,
        source_id=source.id,
        ordinal=1,
        text="abcdef",
    )

    with pytest.raises(BlockOffsetInvalid):
        DocumentBlockService.bulk_create(
            db,
            document_id=document.id,
            blocks=[
                ParsedBlock(
                    ordinal=2,
                    block_type="text",
                    text="cd",
                    page_no=None,
                    char_start=2,
                    char_end=4,
                ),
                ParsedBlock(
                    ordinal=3,
                    block_type="text",
                    text="ef",
                    page_no=None,
                    char_start=4,
                    char_end=6,
                ),
            ],
        )
    assert DocumentBlockService.count(db, document_id=document.id) == 0


def test_block_ordinal_duplicate_is_rejected(db) -> None:
    dataset = DatasetService.create(db, name="block-ordinal-duplicate")
    source = _source(db, dataset.id)
    document_set = _document_set(db, dataset.id)
    document = DocumentService.create(
        db,
        document_set_id=document_set.id,
        source_id=source.id,
        ordinal=1,
        text="abcdef",
    )

    with pytest.raises(BlockOffsetInvalid):
        DocumentBlockService.bulk_create(
            db,
            document_id=document.id,
            blocks=[
                ParsedBlock(
                    ordinal=1,
                    block_type="text",
                    text="ab",
                    page_no=None,
                    char_start=0,
                    char_end=2,
                ),
                ParsedBlock(
                    ordinal=1,
                    block_type="text",
                    text="cd",
                    page_no=None,
                    char_start=2,
                    char_end=4,
                ),
            ],
        )
    assert DocumentBlockService.count(db, document_id=document.id) == 0


def test_block_ordinal_order_must_follow_canonical_text(db) -> None:
    dataset = DatasetService.create(db, name="block-ordinal-order")
    source = _source(db, dataset.id)
    document_set = _document_set(db, dataset.id)
    document = DocumentService.create(
        db,
        document_set_id=document_set.id,
        source_id=source.id,
        ordinal=1,
        text="abcdef",
    )

    with pytest.raises(BlockOffsetInvalid):
        DocumentBlockService.bulk_create(
            db,
            document_id=document.id,
            blocks=[
                ParsedBlock(
                    ordinal=1,
                    block_type="text",
                    text="ef",
                    page_no=None,
                    char_start=4,
                    char_end=6,
                ),
                ParsedBlock(
                    ordinal=2,
                    block_type="text",
                    text="ab",
                    page_no=None,
                    char_start=0,
                    char_end=2,
                ),
            ],
        )
    assert DocumentBlockService.count(db, document_id=document.id) == 0


def test_block_offset_validation_and_atomic_batch(db) -> None:
    dataset = DatasetService.create(db, name="bad-offset")
    source = _source(db, dataset.id)
    document_set = _document_set(db, dataset.id)
    document = DocumentService.create(
        db,
        document_set_id=document_set.id,
        source_id=source.id,
        ordinal=1,
        text="abcdef",
    )

    with pytest.raises(BlockOffsetInvalid):
        DocumentBlockService.bulk_create(
            db,
            document_id=document.id,
            blocks=[
                ParsedBlock(
                    ordinal=1,
                    block_type="text",
                    text="abcd",
                    page_no=None,
                    char_start=0,
                    char_end=4,
                ),
                ParsedBlock(
                    ordinal=2,
                    block_type="text",
                    text="WRONG",
                    page_no=None,
                    char_start=2,
                    char_end=7,
                ),
            ],
        )
    assert DocumentBlockService.count(db, document_id=document.id) == 0

    with pytest.raises(BlockOffsetInvalid):
        DocumentBlockService.bulk_create(
            db,
            document_id=document.id,
            blocks=[
                ParsedBlock(
                    ordinal=1,
                    block_type="text",
                    text="abcdefx",
                    page_no=None,
                    char_start=0,
                    char_end=7,
                )
            ],
        )


def test_document_set_freezes_content_after_ready(db) -> None:
    dataset = DatasetService.create(db, name="frozen")
    source = _source(db, dataset.id)
    document_set = _document_set(db, dataset.id)
    document = DocumentService.create(
        db,
        document_set_id=document_set.id,
        source_id=source.id,
        ordinal=1,
        text="hello",
    )
    DocumentSetService.mark_status(db, document_set.id, status="ready")

    source2 = _source(db, dataset.id, name="second.txt")
    with pytest.raises(DocumentSetClosed):
        DocumentService.create(
            db,
            document_set_id=document_set.id,
            source_id=source2.id,
            ordinal=2,
            text="world",
        )

    with pytest.raises(DocumentSetClosed):
        DocumentBlockService.bulk_create(
            db,
            document_id=document.id,
            blocks=[
                ParsedBlock(
                    ordinal=1,
                    block_type="text",
                    text="hello",
                    page_no=None,
                    char_start=0,
                    char_end=5,
                )
            ],
        )


def test_duplicate_source_document_is_rejected(db) -> None:
    dataset = DatasetService.create(db, name="duplicate-doc")
    source = _source(db, dataset.id)
    document_set = _document_set(db, dataset.id)
    DocumentService.create(
        db,
        document_set_id=document_set.id,
        source_id=source.id,
        ordinal=1,
        text="hello",
    )
    with pytest.raises(DuplicateSourceDocument):
        DocumentService.create(
            db,
            document_set_id=document_set.id,
            source_id=source.id,
            ordinal=2,
            text="again",
        )


def test_document_other_integrity_error_is_not_misclassified(db) -> None:
    from sqlalchemy import select
    from sqlalchemy.exc import IntegrityError

    dataset = DatasetService.create(db, name="integrity-other")
    source = _source(db, dataset.id)
    document_set = _document_set(db, dataset.id)

    with pytest.raises(IntegrityError):
        DocumentService.create(
            db,
            document_set_id=document_set.id,
            source_id=source.id,
            ordinal=1,
            text="hello",
            page_count=-1,
        )

    # rollback was performed by the service; the Session remains usable.
    assert db.scalar(select(1)) == 1


def test_block_service_does_not_commit_unrelated_pending_changes(db) -> None:
    from app.modules.rag.errors import RagTransactionConflict
    from app.modules.rag.models import RagDataset

    dataset = DatasetService.create(db, name="pending")
    source = _source(db, dataset.id)
    document_set = _document_set(db, dataset.id)
    document = DocumentService.create(
        db,
        document_set_id=document_set.id,
        source_id=source.id,
        ordinal=1,
        text="abcdef",
    )

    pending = RagDataset(id=_id("rdst"), name="should-not-commit")
    db.add(pending)
    with pytest.raises(RagTransactionConflict):
        DocumentBlockService.bulk_create(
            db,
            document_id=document.id,
            blocks=[
                ParsedBlock(
                    ordinal=1,
                    block_type="text",
                    text="abcdef",
                    page_no=None,
                    char_start=0,
                    char_end=6,
                )
            ],
        )
    assert pending in db.new
    assert db.get(RagDataset, pending.id) is None
    db.rollback()
    assert DocumentBlockService.count(db, document_id=document.id) == 0


def test_block_unique_conflict_leaves_no_partial_batch(db) -> None:
    from sqlalchemy.exc import IntegrityError

    dataset = DatasetService.create(db, name="block-unique")
    source = _source(db, dataset.id)
    document_set = _document_set(db, dataset.id)
    document = DocumentService.create(
        db,
        document_set_id=document_set.id,
        source_id=source.id,
        ordinal=1,
        text="abcdef",
    )
    DocumentBlockService.bulk_create(
        db,
        document_id=document.id,
        blocks=[
            ParsedBlock(
                ordinal=1,
                block_type="text",
                text="abc",
                page_no=None,
                char_start=0,
                char_end=3,
            )
        ],
    )

    with pytest.raises(IntegrityError):
        DocumentBlockService.bulk_create(
            db,
            document_id=document.id,
            blocks=[
                ParsedBlock(
                    ordinal=2,
                    block_type="text",
                    text="def",
                    page_no=None,
                    char_start=3,
                    char_end=6,
                ),
                ParsedBlock(
                    ordinal=1,
                    block_type="text",
                    text="abc",
                    page_no=None,
                    char_start=0,
                    char_end=3,
                ),
            ],
        )
    assert DocumentBlockService.count(db, document_id=document.id) == 1
    assert [
        block.ordinal for block in DocumentBlockService.list(
            db, document_id=document.id
        ).items
    ] == [1]


def test_document_set_transition_table_and_failure_terminal(db) -> None:
    dataset = DatasetService.create(db, name="transitions")

    partial = _document_set(db, dataset.id)
    DocumentSetService.mark_status(db, partial.id, status="partial")
    with pytest.raises(DocumentSetStatusInvalid):
        DocumentSetService.mark_status(db, partial.id, status="ready")

    failed = _document_set(db, dataset.id)
    DocumentSetService.mark_status(db, failed.id, status="failed")
    with pytest.raises(DocumentSetStatusInvalid):
        DocumentSetService.mark_status(db, failed.id, status="building")

    ready = _document_set(db, dataset.id)
    DocumentSetService.mark_status(db, ready.id, status="ready")
    # Same terminal status may update lifecycle counts only.
    updated = DocumentSetService.mark_status(
        db, ready.id, status="ready", source_count=2
    )
    assert updated.status == "ready"
    assert updated.source_count == 2


def test_all_mutating_services_reject_dirty_session(db) -> None:
    from app.modules.rag.errors import RagTransactionConflict
    from app.modules.rag.models import RagDataset

    pending = RagDataset(id=_id("rdst"), name="dirty")
    db.add(pending)
    with pytest.raises(RagTransactionConflict):
        DatasetService.create(db, name="other")
    with pytest.raises(RagTransactionConflict):
        DocumentSetService.create(
            db,
            dataset_id=pending.id,
            parser_config={},
            source_set_hash="f" * 64,
        )
    db.rollback()
