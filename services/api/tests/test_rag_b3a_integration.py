"""B3-A5 integration: M05 Runtime + M03 Document/Page/Block shared UoW.

These tests are written for the project's real PostgreSQL test fixture and are
intentionally NOT executed until the Owner authorizes the test-database
migration.  They exercise transaction visibility, rollback, lease-guarded
content persistence, and the Block→Page relationship without mocking SQLAlchemy
commit/rollback.
"""

from __future__ import annotations

from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.db import SessionLocal
from app.modules.execution.errors import StaleLease
from app.modules.execution.models import ExecutionJob, ExecutionRun, ExecutionStep
from app.modules.execution.results import StepResult
from app.modules.execution.service import (
    JobSpec,
    assert_current_job_lease,
    claim_job,
    create_run_with_step_jobs,
    finish_job,
    lock_current_job_lease,
)
from app.modules.rag.errors import BlockOffsetInvalid, DatasetNotFound
from app.modules.rag.models import (
    RagDocument,
    RagDocumentBlock,
    RagDocumentPage,
    RagDocumentSet,
    RagSource,
)
from app.modules.rag.parser_contracts import ParsedBlock
from app.modules.rag.schemas import PageCreate
from app.modules.rag.services.blocks import DocumentBlockService
from app.modules.rag.services.datasets import DatasetService
from app.modules.rag.services.document_sets import DocumentSetService
from app.modules.rag.services.documents import DocumentService
from app.modules.rag.services.pages import PageService


def _id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex}"


def _source(
    db,
    dataset_id: str,
    *,
    name: str = "book.pdf",
    media_type: str = "application/pdf",
) -> RagSource:
    source = RagSource(
        id=_id("rsrc"),
        dataset_id=dataset_id,
        original_filename=name,
        storage_key=f"sources/{uuid4().hex}",
        media_type=media_type,
        size_bytes=6,
        sha256=uuid4().hex + uuid4().hex,
    )
    db.add(source)
    db.commit()
    return source


def _run_kwargs(
    *, dataset_id: str, source_id: str, idempotency_key: str | None = None
) -> dict:
    return {
        "scope_type": "rag_dataset",
        "scope_id": dataset_id,
        "pipeline": "dataset",
        "stage": "parsing",
        "config_snapshot": {"kind": "b3a-integration"},
        "config_hash": "a" * 64,
        "fingerprint": "b" * 64,
        "step_key": "parse_sources",
        "ordinal": 1,
        "jobs": (
            JobSpec(
                job_key=f"parse_source:{source_id}",
                kind="parse_source",
                payload={"source_id": source_id},
                max_attempts=3,
            ),
        ),
        "idempotency_key": idempotency_key or _id("idem"),
    }


def _document_set(
    db, *, dataset_id: str, parse_run_id: str | None = None, commit: bool = True
) -> RagDocumentSet:
    dto = DocumentSetService.create(
        db,
        dataset_id=dataset_id,
        parser_config={"kind": "fixture"},
        source_set_hash=uuid4().hex + uuid4().hex,
        parser_id="fixture",
        parser_version="1",
        parse_run_id=parse_run_id,
        commit=commit,
    )
    model = db.get(RagDocumentSet, dto.id)
    assert model is not None
    return model


def test_m05_and_m03_commit_one_shared_uow() -> None:
    with SessionLocal() as session:
        dataset = DatasetService.create(session, name="b3a-shared-commit")
        source = _source(session, dataset.id)
        created = create_run_with_step_jobs(
            session,
            **_run_kwargs(dataset_id=dataset.id, source_id=source.id),
            commit=False,
        )
        document_set = _document_set(
            session,
            dataset_id=dataset.id,
            parse_run_id=created.run_id,
            commit=False,
        )
        document_set_id = document_set.id
        dataset_id = dataset.id
        session.commit()

    with SessionLocal() as probe:
        run = probe.get(ExecutionRun, created.run_id)
        step = probe.get(ExecutionStep, created.step_id)
        job = probe.get(ExecutionJob, created.job_ids[0])
        document_set = probe.get(RagDocumentSet, document_set_id)
        assert run is not None and run.scope_id == dataset_id
        assert step is not None and step.run_id == run.id
        assert job is not None and job.run_id == run.id
        assert document_set is not None
        assert document_set.parse_run_id == run.id


def test_shared_uow_rollback_removes_m05_and_document_set() -> None:
    with SessionLocal() as session:
        dataset = DatasetService.create(session, name="b3a-shared-rollback")
        source = _source(session, dataset.id)
        created = create_run_with_step_jobs(
            session,
            **_run_kwargs(dataset_id=dataset.id, source_id=source.id),
            commit=False,
        )
        document_set = _document_set(
            session,
            dataset_id=dataset.id,
            parse_run_id=created.run_id,
            commit=False,
        )
        document_set_id = document_set.id
        session.rollback()

    with SessionLocal() as probe:
        assert probe.get(ExecutionRun, created.run_id) is None
        assert probe.get(RagDocumentSet, document_set_id) is None


def test_document_set_failure_rolls_back_m05_aggregate() -> None:
    with SessionLocal() as session:
        dataset = DatasetService.create(session, name="b3a-set-failure")
        source = _source(session, dataset.id)
        created = create_run_with_step_jobs(
            session,
            **_run_kwargs(dataset_id=dataset.id, source_id=source.id),
            commit=False,
        )
        with pytest.raises(DatasetNotFound):
            _document_set(
                session,
                dataset_id=_id("rdst_missing"),
                parse_run_id=created.run_id,
                commit=False,
            )
        session.rollback()

    with SessionLocal() as probe:
        assert probe.get(ExecutionRun, created.run_id) is None
        assert (
            probe.scalar(
                select(RagDocumentSet).where(
                    RagDocumentSet.parse_run_id == created.run_id
                )
            )
            is None
        )


def _committed_parse_context(prefix: str) -> tuple[str, str, str, str, str]:
    with SessionLocal() as session:
        dataset = DatasetService.create(session, name=f"{prefix}-{uuid4().hex}")
        source = _source(session, dataset.id)
        created = create_run_with_step_jobs(
            session,
            **_run_kwargs(dataset_id=dataset.id, source_id=source.id),
        )
        document_set = _document_set(
            session, dataset_id=dataset.id, parse_run_id=created.run_id
        )
        return dataset.id, source.id, created.run_id, created.job_ids[0], document_set.id


def _claim(job_id: str):
    with SessionLocal() as session:
        claimed = claim_job(session, worker_id="b3a-integration", lease_seconds=60)
        assert claimed is not None
        assert claimed.job_id == job_id
        return claimed


def _commit_content(prefix: str):
    _, source_id, run_id, job_id, document_set_id = _committed_parse_context(prefix)
    claimed = _claim(job_id)

    with SessionLocal() as session:
        lock_current_job_lease(
            session,
            job_id=claimed.job_id,
            lease_token=claimed.lease_token,
            attempt_id=claimed.attempt_id,
        )
        document = DocumentService.create(
            session,
            document_set_id=document_set_id,
            source_id=source_id,
            ordinal=1,
            text="abcdef",
            page_count=1,
            commit=False,
        )
        document_id = document.id
        PageService.bulk_create(
            session,
            document_id=document_id,
            pages=[
                PageCreate(
                    page_no=1,
                    char_start=0,
                    char_end=6,
                    parse_status="succeeded",
                )
            ],
            commit=False,
        )
        DocumentBlockService.bulk_create(
            session,
            document_id=document_id,
            blocks=[
                ParsedBlock(
                    ordinal=1,
                    block_type="text",
                    text="abcdef",
                    page_no=1,
                    char_start=0,
                    char_end=6,
                )
            ],
            commit=False,
        )
        assert_current_job_lease(
            session,
            job_id=claimed.job_id,
            lease_token=claimed.lease_token,
            attempt_id=claimed.attempt_id,
        )
        session.commit()
    return claimed, document_id, run_id


def test_lease_guarded_content_commit_then_finish_job() -> None:
    claimed, document_id, run_id = _commit_content("b3a-content-commit")

    with SessionLocal() as session:
        finish_job(
            session,
            job_id=claimed.job_id,
            lease_token=claimed.lease_token,
            attempt_id=claimed.attempt_id,
            result=StepResult(status="succeeded", result={"ok": True}),
        )

    with SessionLocal() as probe:
        document = probe.get(RagDocument, document_id)
        assert document is not None
        assert probe.scalar(
            select(RagDocumentPage).where(
                RagDocumentPage.document_id == document_id,
                RagDocumentPage.page_no == 1,
            )
        ) is not None
        assert probe.scalar(
            select(RagDocumentBlock).where(
                RagDocumentBlock.document_id == document_id,
                RagDocumentBlock.ordinal == 1,
            )
        ) is not None
        job = probe.get(ExecutionJob, claimed.job_id)
        run = probe.get(ExecutionRun, run_id)
        assert job is not None and job.status == "succeeded"
        assert run is not None and run.status == "succeeded"


def test_stale_lease_finish_does_not_rollback_committed_content() -> None:
    claimed, document_id, run_id = _commit_content("b3a-stale-finish")

    with SessionLocal() as session:
        with pytest.raises(StaleLease):
            finish_job(
                session,
                job_id=claimed.job_id,
                lease_token=claimed.lease_token + 1,
                attempt_id=claimed.attempt_id,
                result=StepResult(status="succeeded"),
            )

    with SessionLocal() as probe:
        assert probe.get(RagDocument, document_id) is not None
        assert probe.scalar(
            select(RagDocumentPage).where(
                RagDocumentPage.document_id == document_id,
                RagDocumentPage.page_no == 1,
            )
        ) is not None
        assert probe.scalar(
            select(RagDocumentBlock).where(
                RagDocumentBlock.document_id == document_id,
                RagDocumentBlock.ordinal == 1,
            )
        ) is not None
        job = probe.get(ExecutionJob, claimed.job_id)
        run = probe.get(ExecutionRun, run_id)
        assert job is not None and job.status == "running"
        assert run is not None and run.status != "succeeded"


def test_content_rollback_leaves_job_running_and_no_content() -> None:
    _, source_id, _, job_id, document_set_id = _committed_parse_context(
        "b3a-content-rollback"
    )
    claimed = _claim(job_id)

    with SessionLocal() as session:
        lock_current_job_lease(
            session,
            job_id=claimed.job_id,
            lease_token=claimed.lease_token,
            attempt_id=claimed.attempt_id,
        )
        document = DocumentService.create(
            session,
            document_set_id=document_set_id,
            source_id=source_id,
            ordinal=1,
            text="abcdef",
            page_count=1,
            commit=False,
        )
        document_id = document.id
        PageService.bulk_create(
            session,
            document_id=document_id,
            pages=[
                PageCreate(
                    page_no=1,
                    char_start=0,
                    char_end=6,
                    parse_status="succeeded",
                )
            ],
            commit=False,
        )
        session.rollback()

    with SessionLocal() as probe:
        assert probe.get(RagDocument, document_id) is None
        assert probe.scalar(
            select(RagDocumentPage).where(
                RagDocumentPage.document_id == document_id
            )
        ) is None
        job = probe.get(ExecutionJob, claimed.job_id)
        assert job is not None and job.status == "running"


def test_block_cannot_reference_page_from_another_document() -> None:
    with SessionLocal() as session:
        dataset = DatasetService.create(session, name="b3a-page-scope")
        source_one = _source(session, dataset.id, name="one.pdf")
        source_two = _source(session, dataset.id, name="two.pdf")
        document_set = _document_set(session, dataset_id=dataset.id)

        document_one = DocumentService.create(
            session,
            document_set_id=document_set.id,
            source_id=source_one.id,
            ordinal=1,
            text="abcdef",
            page_count=1,
        )
        PageService.bulk_create(
            session,
            document_id=document_one.id,
            pages=[
                PageCreate(
                    page_no=1,
                    char_start=0,
                    char_end=6,
                    parse_status="succeeded",
                )
            ],
        )
        document_two = DocumentService.create(
            session,
            document_set_id=document_set.id,
            source_id=source_two.id,
            ordinal=2,
            text="abcdef",
            page_count=1,
        )

        with pytest.raises(BlockOffsetInvalid):
            DocumentBlockService.bulk_create(
                session,
                document_id=document_two.id,
                blocks=[
                    ParsedBlock(
                        ordinal=1,
                        block_type="text",
                        text="abcdef",
                        page_no=1,
                        char_start=0,
                        char_end=6,
                    )
                ],
            )

        # The composite FK itself must reject a cross-document page reference.
        with pytest.raises(IntegrityError):
            session.add(
                RagDocumentBlock(
                    document_id=document_two.id,
                    ordinal=1,
                    block_type="text",
                    text="abcdef",
                    page_no=1,
                    char_start=0,
                    char_end=6,
                )
            )
            session.commit()
        session.rollback()


def test_block_must_stay_within_parent_page_range() -> None:
    with SessionLocal() as session:
        dataset = DatasetService.create(session, name="b3a-block-range")
        source = _source(session, dataset.id)
        document_set = _document_set(session, dataset_id=dataset.id)
        document = DocumentService.create(
            session,
            document_set_id=document_set.id,
            source_id=source.id,
            ordinal=1,
            text="abc\ndef",
            page_count=2,
        )
        PageService.bulk_create(
            session,
            document_id=document.id,
            pages=[
                PageCreate(
                    page_no=1,
                    char_start=0,
                    char_end=3,
                    parse_status="succeeded",
                ),
                PageCreate(
                    page_no=2,
                    char_start=4,
                    char_end=7,
                    parse_status="succeeded",
                ),
            ],
        )

        with pytest.raises(BlockOffsetInvalid):
            DocumentBlockService.bulk_create(
                session,
                document_id=document.id,
                blocks=[
                    ParsedBlock(
                        ordinal=1,
                        block_type="text",
                        text="abc\ndef",
                        page_no=1,
                        char_start=0,
                        char_end=7,
                    )
                ],
            )

        assert DocumentBlockService.count(session, document_id=document.id) == 0


def test_txt_logical_page_does_not_create_physical_page_row() -> None:
    with SessionLocal() as session:
        dataset = DatasetService.create(session, name="b3a-txt")
        source = _source(
            session, dataset.id, name="book.txt", media_type="text/plain"
        )
        document_set = _document_set(session, dataset_id=dataset.id)
        document = DocumentService.create(
            session,
            document_set_id=document_set.id,
            source_id=source.id,
            ordinal=1,
            text="第一章\n正文",
            page_count=None,
        )
        with pytest.raises(ValueError):
            PageService.bulk_create(
                session,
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

        DocumentBlockService.bulk_create(
            session,
            document_id=document.id,
            blocks=[
                ParsedBlock(
                    ordinal=1,
                    block_type="heading",
                    text="第一章",
                    page_no=None,
                    char_start=0,
                    char_end=3,
                ),
                ParsedBlock(
                    ordinal=2,
                    block_type="text",
                    text="正文",
                    page_no=None,
                    char_start=4,
                    char_end=6,
                ),
            ],
        )

        assert probe_count_pages(session, document.id) == 0
        assert probe_count_blocks(session, document.id) == 2


def probe_count_pages(session, document_id: str) -> int:
    return int(
        session.scalar(
            select(RagDocumentPage).where(
                RagDocumentPage.document_id == document_id
            )
        )
        is not None
    )


def probe_count_blocks(session, document_id: str) -> int:
    from sqlalchemy import func

    return int(
        session.scalar(
            select(func.count())
            .select_from(RagDocumentBlock)
            .where(RagDocumentBlock.document_id == document_id)
        )
        or 0
    )
