"""Shared Unit-of-Work contracts for M03 mutating services (B3-A1).

These tests use real PostgreSQL sessions and observe transaction visibility from
independent ``SessionLocal`` sessions; they do not mock ``commit``/``rollback``.

They are written but intentionally NOT executed by Agent A during A1, because
the pytest session fixture runs ``DROP SCHEMA`` + ``alembic upgrade head`` and
that migration execution requires separate Owner authorization.  The Main Agent
runs them after that authorization.

Coverage:
- ``commit=True`` keeps the legacy service-owned transaction behavior.
- ``commit=False`` leaves COMMIT/ROLLBACK to the caller and is invisible until
  the outer UoW commits.
- Savepoints isolate IntegrityError without discarding the caller's outer UoW.
- ``require_clean_session`` still guards ``commit=True``.
- ``parse_run_id`` idempotent lookup.  The duplicate-rejection assertion needs
  the A2 ``parse_run_id`` unique index (Agent B migration) and is skipped until
  that index exists.
"""

from __future__ import annotations

from uuid import uuid4

import pytest
from sqlalchemy import inspect, select
from sqlalchemy.exc import DataError, IntegrityError, OperationalError

from app.core.db import SessionLocal
from app.modules.rag.errors import (
    BlockOffsetInvalid,
    DuplicateSourceDocument,
    RagTransactionConflict,
)
from app.modules.rag.models import (
    RagDataset,
    RagDocument,
    RagDocumentBlock,
    RagDocumentSet,
    RagSource,
)
from app.modules.rag.parser_contracts import ParsedBlock
from app.modules.rag.services.blocks import DocumentBlockService
from app.modules.rag.services.datasets import DatasetService
from app.modules.rag.services.document_sets import DocumentSetService
from app.modules.rag.services.documents import DocumentService


def _id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex}"


def _new_hash() -> str:
    return uuid4().hex + uuid4().hex


def _source(db, dataset_id: str, *, name: str = "book.txt") -> RagSource:
    """Create a committed Source.  Call before opening an outer UoW."""
    source = RagSource(
        id=_id("rsrc"),
        dataset_id=dataset_id,
        original_filename=name,
        storage_key=f"sources/{uuid4().hex}",
        media_type="text/plain",
        size_bytes=6,
        sha256=_new_hash(),
    )
    db.add(source)
    db.commit()
    return source


def _document_set(
    db,
    dataset_id: str,
    *,
    commit: bool = True,
    parse_run_id: str | None = None,
    source_set_hash: str | None = None,
):
    return DocumentSetService.create(
        db,
        dataset_id=dataset_id,
        parser_config={"kind": "fixture"},
        source_set_hash=source_set_hash or _new_hash(),
        parser_id="fixture",
        parser_version="1",
        parse_run_id=parse_run_id,
        commit=commit,
    )


def _document(db, text: str = "abcdefgh"):
    dataset = DatasetService.create(db, name=f"append-{uuid4().hex}")
    source = _source(db, dataset.id)
    document_set = _document_set(db, dataset.id)
    return DocumentService.create(
        db,
        document_set_id=document_set.id,
        source_id=source.id,
        ordinal=1,
        text=text,
    )


def _block(ordinal: int, text: str, char_start: int, char_end: int) -> ParsedBlock:
    return ParsedBlock(
        ordinal=ordinal,
        block_type="text",
        text=text,
        page_no=None,
        char_start=char_start,
        char_end=char_end,
    )


def _visible(model, pk: str):
    """Read a row from an independent Session; only committed rows appear."""
    with SessionLocal() as probe:
        return probe.get(model, pk)


def _parse_run_unique_index_present(session) -> bool:
    """Detect the A2 unique index/constraint on rag_document_sets.parse_run_id."""
    inspector = inspect(session.get_bind())
    for index in inspector.get_indexes("rag_document_sets"):
        if index.get("unique") and index.get("column_names") == ["parse_run_id"]:
            return True
    for constraint in inspector.get_unique_constraints("rag_document_sets"):
        if constraint.get("column_names") == ["parse_run_id"]:
            return True
    return False


# ---------------------------------------------------------------------------
# commit=True: legacy owned-transaction behavior
# ---------------------------------------------------------------------------


def test_commit_true_keeps_legacy_owned_transaction(db) -> None:
    dataset = DatasetService.create(db, name="uow-commit-true")
    source = _source(db, dataset.id)

    document_set = _document_set(db, dataset.id)
    assert _visible(RagDocumentSet, document_set.id) is not None

    document = DocumentService.create(
        db,
        document_set_id=document_set.id,
        source_id=source.id,
        ordinal=1,
        text="abcdef",
    )
    assert _visible(RagDocument, document.id) is not None

    blocks = DocumentBlockService.bulk_create(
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
    assert _visible(RagDocumentBlock, blocks[0].id) is not None

    updated = DocumentSetService.mark_status(
        db,
        document_set.id,
        status="ready",
        source_count=1,
        document_count=1,
        block_count=1,
    )
    assert updated.status == "ready"
    assert _visible(RagDocumentSet, document_set.id).status == "ready"


# ---------------------------------------------------------------------------
# commit=False: caller owns COMMIT/ROLLBACK
# ---------------------------------------------------------------------------


def test_commit_false_is_invisible_until_outer_commit(db) -> None:
    dataset = DatasetService.create(db, name="uow-invisible")
    source = _source(db, dataset.id)

    document_set = _document_set(db, dataset.id, commit=False)
    document = DocumentService.create(
        db,
        document_set_id=document_set.id,
        source_id=source.id,
        ordinal=1,
        text="hello",
        commit=False,
    )
    blocks = DocumentBlockService.bulk_create(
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
        commit=False,
    )

    # DTOs are built from flushed ORM state.
    assert document_set.status == "building"
    assert document.char_count == 5
    assert blocks[0].text == "hello"

    # Nothing is visible outside the caller's UoW yet.
    assert _visible(RagDocumentSet, document_set.id) is None
    assert _visible(RagDocument, document.id) is None
    assert _visible(RagDocumentBlock, blocks[0].id) is None

    db.commit()

    assert _visible(RagDocumentSet, document_set.id) is not None
    assert _visible(RagDocument, document.id) is not None
    assert _visible(RagDocumentBlock, blocks[0].id) is not None


def test_outer_rollback_removes_commit_false_rows(db) -> None:
    dataset = DatasetService.create(db, name="uow-rollback")
    source = _source(db, dataset.id)

    document_set = _document_set(db, dataset.id, commit=False)
    document = DocumentService.create(
        db,
        document_set_id=document_set.id,
        source_id=source.id,
        ordinal=1,
        text="hello",
        commit=False,
    )
    document_set_id = document_set.id
    document_id = document.id

    assert _visible(RagDocumentSet, document_set_id) is None

    db.rollback()

    assert _visible(RagDocumentSet, document_set_id) is None
    assert _visible(RagDocument, document_id) is None


def test_mark_status_commit_false_waits_for_outer_commit(db) -> None:
    dataset = DatasetService.create(db, name="uow-mark-status")
    document_set = _document_set(db, dataset.id)

    updated = DocumentSetService.mark_status(
        db,
        document_set.id,
        status="ready",
        source_count=1,
        commit=False,
    )
    assert updated.status == "ready"

    assert _visible(RagDocumentSet, document_set.id).status == "building"

    db.commit()

    assert _visible(RagDocumentSet, document_set.id).status == "ready"


def test_mark_status_commit_false_savepoint_failure_keeps_old_state(db) -> None:
    dataset = DatasetService.create(db, name="uow-mark-fail")
    document_set = _document_set(db, dataset.id)

    # 2**31 overflows PostgreSQL INTEGER during flush, triggering a real DB
    # failure inside the SAVEPOINT rather than a validation error before it.
    with pytest.raises(DataError):
        DocumentSetService.mark_status(
            db,
            document_set.id,
            status="ready",
            source_count=2**31,
            commit=False,
        )

    # The savepoint rollback must leave the outer session usable.
    assert db.scalar(select(1)) == 1

    with SessionLocal() as probe:
        current = probe.get(RagDocumentSet, document_set.id)
        assert current is not None
        assert current.status == "building"
        assert current.source_count == 0

    # The caller still owns the outer transaction boundary and can commit
    # unrelated work after the savepoint failure.
    committed = RagDataset(id=_id("rdst"), name="after-savepoint-failure")
    db.add(committed)
    db.commit()
    assert _visible(RagDataset, committed.id) is not None


def test_commit_false_duplicate_source_document_preserves_outer_uow(db) -> None:
    dataset = DatasetService.create(db, name="uow-duplicate")
    source = _source(db, dataset.id)
    document_set = _document_set(db, dataset.id)

    document = DocumentService.create(
        db,
        document_set_id=document_set.id,
        source_id=source.id,
        ordinal=1,
        text="hello",
        commit=False,
    )
    with pytest.raises(DuplicateSourceDocument):
        DocumentService.create(
            db,
            document_set_id=document_set.id,
            source_id=source.id,
            ordinal=2,
            text="again",
            commit=False,
        )

    # A domain duplicate is not an IntegrityError and must not discard the
    # caller's pending first Document.
    assert db.get(RagDocument, document.id) is not None

    db.commit()

    assert _visible(RagDocument, document.id) is not None
    assert (
        DocumentService.get_by_source(
            db, document_set_id=document_set.id, source_id=source.id
        )
        is not None
    )
    assert len(db.scalars(select(RagDocument)).all()) == 1


def test_commit_false_integrity_error_is_isolated_by_savepoint(db) -> None:
    dataset = DatasetService.create(db, name="uow-integrity")
    first_source = _source(db, dataset.id, name="first.txt")
    second_source = _source(db, dataset.id, name="second.txt")
    document_set = _document_set(db, dataset.id)

    document = DocumentService.create(
        db,
        document_set_id=document_set.id,
        source_id=first_source.id,
        ordinal=1,
        text="hello",
        commit=False,
    )

    # page_count=-1 violates a CHECK constraint; this is not the known
    # duplicate-source constraint and must re-raise unchanged.
    with pytest.raises(IntegrityError):
        DocumentService.create(
            db,
            document_set_id=document_set.id,
            source_id=second_source.id,
            ordinal=2,
            text="bad",
            page_count=-1,
            commit=False,
        )

    # The SAVEPOINT rollback keeps the outer UoW usable and the first document.
    assert db.scalar(select(1)) == 1
    assert db.get(RagDocument, document.id) is not None

    db.commit()

    assert _visible(RagDocument, document.id) is not None
    assert (
        DocumentService.get_by_source(
            db, document_set_id=document_set.id, source_id=second_source.id
        )
        is None
    )


def test_commit_false_invalid_ordinal_preserves_outer_uow(db) -> None:
    dataset = DatasetService.create(db, name="uow-ordinal")
    source = _source(db, dataset.id)
    document_set = _document_set(db, dataset.id)
    document = DocumentService.create(
        db,
        document_set_id=document_set.id,
        source_id=source.id,
        ordinal=1,
        text="abcdef",
    )

    pending = RagDataset(id=_id("rdst"), name="outer-pending-ordinal")
    db.add(pending)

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
            commit=False,
        )

    assert db.scalar(select(1)) == 1
    assert _visible(RagDataset, pending.id) is None

    db.commit()

    assert _visible(RagDataset, pending.id) is not None
    assert DocumentBlockService.count(db, document_id=document.id) == 0


def test_append_single_block_to_existing_document(db) -> None:
    document = _document(db, text="abcdefgh")
    DocumentBlockService.bulk_create(
        db,
        document_id=document.id,
        blocks=[_block(1, "abcd", 0, 4)],
    )
    appended = DocumentBlockService.bulk_create(
        db,
        document_id=document.id,
        blocks=[_block(2, "efgh", 4, 8)],
    )
    assert [block.ordinal for block in appended] == [2]
    assert [
        block.ordinal
        for block in DocumentBlockService.list(db, document_id=document.id).items
    ] == [1, 2]


def test_append_multiple_blocks_to_existing_document(db) -> None:
    document = _document(db, text="abcdef")
    DocumentBlockService.bulk_create(
        db,
        document_id=document.id,
        blocks=[_block(1, "ab", 0, 2)],
    )
    appended = DocumentBlockService.bulk_create(
        db,
        document_id=document.id,
        blocks=[_block(2, "cd", 2, 4), _block(3, "ef", 4, 6)],
    )
    assert [block.ordinal for block in appended] == [2, 3]
    assert [
        block.ordinal
        for block in DocumentBlockService.list(db, document_id=document.id).items
    ] == [1, 2, 3]


def test_append_ordinal_gap_is_rejected(db) -> None:
    document = _document(db, text="abcdef")
    DocumentBlockService.bulk_create(
        db,
        document_id=document.id,
        blocks=[_block(1, "ab", 0, 2), _block(2, "cd", 2, 4)],
    )
    with pytest.raises(BlockOffsetInvalid):
        DocumentBlockService.bulk_create(
            db,
            document_id=document.id,
            blocks=[_block(4, "ef", 4, 6)],
        )
    assert DocumentBlockService.count(db, document_id=document.id) == 2


def test_append_overlapping_ordinal_hits_db_unique(db) -> None:
    document = _document(db, text="abcdef")
    DocumentBlockService.bulk_create(
        db,
        document_id=document.id,
        blocks=[_block(1, "ab", 0, 2), _block(2, "cd", 2, 4)],
    )
    with pytest.raises(IntegrityError):
        DocumentBlockService.bulk_create(
            db,
            document_id=document.id,
            blocks=[_block(2, "cd", 2, 4), _block(3, "ef", 4, 6)],
        )
    assert DocumentBlockService.count(db, document_id=document.id) == 2


def test_append_overlap_preserves_db_unique_error_path_after_existing_canonical_order(
    db,
) -> None:
    document = _document(db, text="abcdefgh")
    DocumentBlockService.bulk_create(
        db,
        document_id=document.id,
        blocks=[_block(1, "ab", 0, 2), _block(2, "cd", 2, 4)],
    )

    # Ordinal 1 exists and its char_start (0) is before existing last char_start
    # (2).  This must reach the DB unique constraint, not be rejected by the
    # cross-boundary canonical-order check.
    with pytest.raises(IntegrityError):
        DocumentBlockService.bulk_create(
            db,
            document_id=document.id,
            blocks=[_block(1, "ab", 0, 2)],
            commit=False,
        )

    assert DocumentBlockService.count(db, document_id=document.id) == 2
    assert db.scalar(select(1)) == 1
    db.rollback()
    assert DocumentBlockService.count(db, document_id=document.id) == 2


def test_append_batch_internal_gap_is_rejected(db) -> None:
    document = _document(db, text="abcdefgh")
    DocumentBlockService.bulk_create(
        db,
        document_id=document.id,
        blocks=[_block(1, "ab", 0, 2)],
    )
    with pytest.raises(BlockOffsetInvalid):
        DocumentBlockService.bulk_create(
            db,
            document_id=document.id,
            blocks=[_block(3, "cd", 2, 4), _block(5, "ef", 4, 6)],
        )
    assert DocumentBlockService.count(db, document_id=document.id) == 1


def test_append_order_must_follow_canonical_text(db) -> None:
    document = _document(db, text="abcdefgh")
    DocumentBlockService.bulk_create(
        db,
        document_id=document.id,
        blocks=[_block(1, "ab", 0, 2)],
    )
    with pytest.raises(BlockOffsetInvalid):
        DocumentBlockService.bulk_create(
            db,
            document_id=document.id,
            blocks=[_block(2, "gh", 6, 8), _block(3, "cd", 2, 4)],
        )
    assert DocumentBlockService.count(db, document_id=document.id) == 1


def test_append_failure_leaves_no_partial_block(db) -> None:
    document = _document(db, text="abcdef")
    DocumentBlockService.bulk_create(
        db,
        document_id=document.id,
        blocks=[_block(1, "ab", 0, 2)],
    )
    with pytest.raises(BlockOffsetInvalid):
        DocumentBlockService.bulk_create(
            db,
            document_id=document.id,
            blocks=[_block(2, "cd", 2, 4), _block(3, "wrong", 4, 6)],
        )
    assert DocumentBlockService.count(db, document_id=document.id) == 1


def test_append_holds_document_row_lock(db) -> None:
    document = _document(db, text="abcdef")
    DocumentBlockService.bulk_create(
        db,
        document_id=document.id,
        blocks=[_block(1, "ab", 0, 2)],
    )

    with SessionLocal() as session_a:
        DocumentBlockService.bulk_create(
            session_a,
            document_id=document.id,
            blocks=[_block(2, "cd", 2, 4)],
            commit=False,
        )
        with SessionLocal() as session_b:
            with pytest.raises(OperationalError):
                session_b.execute(
                    select(RagDocument)
                    .where(RagDocument.id == document.id)
                    .with_for_update(nowait=True)
                )
            session_b.rollback()
        session_a.rollback()

    with SessionLocal() as session_b:
        locked = session_b.execute(
            select(RagDocument)
            .where(RagDocument.id == document.id)
            .with_for_update(nowait=True)
        ).scalar_one()
        assert locked.id == document.id
        session_b.rollback()


def test_commit_false_block_conflict_leaves_no_partial_batch(db) -> None:
    dataset = DatasetService.create(db, name="uow-block")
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
            commit=False,
        )

    # The whole SAVEPOINT batch is rolled back; the committed block remains and
    # the outer transaction is still usable.
    assert DocumentBlockService.count(db, document_id=document.id) == 1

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
            )
        ],
        commit=False,
    )
    db.commit()

    assert [
        block.ordinal
        for block in DocumentBlockService.list(db, document_id=document.id).items
    ] == [1, 2]


# ---------------------------------------------------------------------------
# Caller-owned pending state belongs to the same UoW
# ---------------------------------------------------------------------------


def test_commit_false_preserves_unrelated_pending_outer_objects(db) -> None:
    dataset = DatasetService.create(db, name="uow-pending")
    pending = RagDataset(id=_id("rdst"), name="outer-pending")
    db.add(pending)

    document_set = _document_set(db, dataset.id, commit=False)

    # begin_nested() flushed the pending Dataset as part of the caller's UoW;
    # the service must not roll it back or commit it independently.
    assert db.get(RagDataset, pending.id) is not None
    assert _visible(RagDataset, pending.id) is None

    db.commit()

    assert _visible(RagDataset, pending.id) is not None
    assert _visible(RagDocumentSet, document_set.id) is not None


def test_commit_false_failure_preserves_unrelated_pending_outer_objects(db) -> None:
    dataset = DatasetService.create(db, name="uow-pending-fail")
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

    pending = RagDataset(id=_id("rdst"), name="outer-pending-on-failure")
    db.add(pending)

    with pytest.raises(IntegrityError):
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
            commit=False,
        )

    # The savepoint rollback must not discard the caller's already-flushed
    # object, which is outside that savepoint.
    assert db.get(RagDataset, pending.id) is not None
    assert _visible(RagDataset, pending.id) is None

    db.rollback()
    assert _visible(RagDataset, pending.id) is None


# ---------------------------------------------------------------------------
# require_clean_session still guards commit=True
# ---------------------------------------------------------------------------


def test_require_clean_session_still_guards_commit_true(db) -> None:
    dataset = DatasetService.create(db, name="uow-dirty")
    source = _source(db, dataset.id)
    document_set = _document_set(db, dataset.id)
    document = DocumentService.create(
        db,
        document_set_id=document_set.id,
        source_id=source.id,
        ordinal=1,
        text="abcdef",
    )

    pending = RagDataset(id=_id("rdst"), name="dirty")
    db.add(pending)

    with pytest.raises(RagTransactionConflict):
        _document_set(db, dataset.id)
    with pytest.raises(RagTransactionConflict):
        DocumentSetService.mark_status(db, document_set.id, status="ready")
    with pytest.raises(RagTransactionConflict):
        DocumentService.create(
            db,
            document_set_id=document_set.id,
            source_id=source.id,
            ordinal=2,
            text="x",
        )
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

    db.rollback()


# ---------------------------------------------------------------------------
# Idempotent parse_run_id lookup
# ---------------------------------------------------------------------------


def test_get_by_parse_run_id_lookup(db) -> None:
    dataset = DatasetService.create(db, name="uow-parse-run")
    parse_run_id = _id("run")

    document_set = _document_set(db, dataset.id, parse_run_id=parse_run_id)

    found = DocumentSetService.get_by_parse_run_id(db, parse_run_id)
    assert found is not None
    assert found.id == document_set.id

    assert DocumentSetService.get_by_parse_run_id(db, _id("missing")) is None
    # A NULL id must never match legacy DocumentSets with NULL parse_run_id.
    assert DocumentSetService.get_by_parse_run_id(db, None) is None


def test_parse_run_id_duplicate_is_rejected_after_a2_index(db) -> None:
    if not _parse_run_unique_index_present(db):
        pytest.skip(
            "requires A2 rag_document_sets.parse_run_id unique index "
            "(Agent B migration); not present yet"
        )

    dataset = DatasetService.create(db, name="uow-parse-run-unique")
    parse_run_id = _id("run")

    first = _document_set(db, dataset.id, parse_run_id=parse_run_id)

    # commit=True: the IntegrityError propagates and the caller rolls back.
    with pytest.raises(IntegrityError):
        _document_set(db, dataset.id, parse_run_id=parse_run_id)
    db.rollback()

    # commit=False: the SAVEPOINT isolates the conflict and leaves the outer
    # transaction usable.
    with pytest.raises(IntegrityError):
        _document_set(db, dataset.id, parse_run_id=parse_run_id, commit=False)
    assert db.scalar(select(1)) == 1
    db.rollback()

    found = DocumentSetService.get_by_parse_run_id(db, parse_run_id)
    assert found is not None
    assert found.id == first.id
