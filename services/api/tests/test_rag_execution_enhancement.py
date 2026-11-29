"""M05 Runtime Enhancement: lease guard, atomic Job sets and shared UoW."""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from sqlalchemy import func, select

from app.core.db import SessionLocal
from app.core.utils import utcnow
from app.modules.execution.config import ExecutionConfig
from app.modules.execution.errors import IdempotencyConflict, RunIncomplete, StaleLease
from app.modules.execution.models import (
    ExecutionJob,
    ExecutionRun,
    ExecutionStep,
)
from app.modules.execution.results import StepResult
from app.modules.execution.service import (
    JobSpec,
    claim_job,
    assert_current_job_lease,
    create_run_with_step_jobs,
    finish_job,
    lock_current_job_lease,
    recover_expired,
)
from app.modules.rag.models import RagDataset


SCOPE = "test_scope"
SCOPE_ID = "scope_enhancement"


def _specs(
    *,
    keys: tuple[str, ...] = ("a", "b", "c"),
    max_attempts: int = 3,
) -> tuple[JobSpec, ...]:
    return tuple(
        JobSpec(
            job_key=key,
            kind="test.job",
            payload={"key": key},
            max_attempts=max_attempts,
        )
        for key in keys
    )


def _batch_kwargs(
    *,
    key: str | None = "batch-key",
    specs: tuple[JobSpec, ...] | None = None,
    app_git_sha: str | None = None,
) -> dict:
    return {
        "scope_type": SCOPE,
        "scope_id": SCOPE_ID,
        "pipeline": "test_pipeline",
        "stage": "test_stage",
        "config_snapshot": {"kind": "test"},
        "config_hash": "a" * 64,
        "fingerprint": "b" * 64,
        "step_key": "stage",
        "ordinal": 1,
        "jobs": specs if specs is not None else _specs(),
        "idempotency_key": key,
        "app_git_sha": app_git_sha,
    }


def _counts() -> tuple[int, int, int]:
    with SessionLocal() as session:
        return (
            int(session.scalar(select(func.count()).select_from(ExecutionRun)) or 0),
            int(session.scalar(select(func.count()).select_from(ExecutionStep)) or 0),
            int(session.scalar(select(func.count()).select_from(ExecutionJob)) or 0),
        )


def _claimed() -> tuple[str, object]:
    with SessionLocal() as session:
        created = create_run_with_step_jobs(session, **_batch_kwargs(key=None, specs=_specs(keys=("a",))))
    with SessionLocal() as session:
        claimed = claim_job(session, worker_id="lease-test", lease_seconds=60)
        assert claimed is not None
        return created.run_id, claimed


# ---------------------------------------------------------------------------
# Lease Guard
# ---------------------------------------------------------------------------


def test_lease_guard_allows_business_and_execution_update_in_one_transaction() -> None:
    run_id, claimed = _claimed()
    with SessionLocal() as session:
        session.add(RagDataset(name="shared-uow-result"))
        job, attempt = lock_current_job_lease(
            session,
            job_id=claimed.job_id,
            lease_token=claimed.lease_token,
            attempt_id=claimed.attempt_id,
        )
        assert job.status == "running"
        assert attempt.fencing_token == job.lease_token
        # Re-validate after the business row is pending, before M05 finish.
        assert_current_job_lease(
            session,
            job_id=claimed.job_id,
            lease_token=claimed.lease_token,
            attempt_id=claimed.attempt_id,
        )
        finish_job(
            session,
            job_id=claimed.job_id,
            lease_token=claimed.lease_token,
            attempt_id=claimed.attempt_id,
            result=StepResult(status="succeeded", result={"ok": True}),
            commit=False,
        )
        # commit=False must not make either write visible outside the UoW.
        with SessionLocal() as probe:
            assert probe.get(ExecutionJob, claimed.job_id).status == "running"
            assert (
                probe.scalar(
                    select(RagDataset).where(RagDataset.name == "shared-uow-result")
                )
                is None
            )
        session.commit()

    with SessionLocal() as session:
        run = session.get(ExecutionRun, run_id)
        job = session.get(ExecutionJob, claimed.job_id)
        dataset = session.scalar(select(RagDataset).where(RagDataset.name == "shared-uow-result"))
        assert run is not None and run.status == "succeeded"
        assert job is not None and job.status == "succeeded"
        assert dataset is not None


def test_lease_guard_rejects_wrong_token_and_wrong_attempt() -> None:
    _, claimed = _claimed()
    with SessionLocal() as session:
        with pytest.raises(StaleLease):
            lock_current_job_lease(
                session,
                job_id=claimed.job_id,
                lease_token=claimed.lease_token + 1,
                attempt_id=claimed.attempt_id,
            )
        # The guard does not roll back the caller's session.
        assert session.scalar(select(1)) == 1

        with pytest.raises(StaleLease):
            lock_current_job_lease(
                session,
                job_id=claimed.job_id,
                lease_token=claimed.lease_token,
                attempt_id="ratt_unknown",
            )
        assert session.scalar(select(1)) == 1


def test_lease_guard_rejects_expired_lease() -> None:
    _, claimed = _claimed()
    with SessionLocal() as session:
        with pytest.raises(StaleLease):
            lock_current_job_lease(
                session,
                job_id=claimed.job_id,
                lease_token=claimed.lease_token,
                attempt_id=claimed.attempt_id,
                now=utcnow().replace(year=utcnow().year + 1),
            )


def test_old_attempt_cannot_use_new_lease() -> None:
    _, first = _claimed()
    future = utcnow() + timedelta(seconds=61)
    with SessionLocal() as session:
        recover_expired(
            session,
            config=ExecutionConfig.from_env(worker_id="lease-test"),
            now=future,
        )
    with SessionLocal() as session:
        second = claim_job(
            session, worker_id="lease-test", lease_seconds=60, now=future
        )
        assert second is not None
        assert second.attempt_id != first.attempt_id

    with SessionLocal() as session:
        with pytest.raises(StaleLease):
            lock_current_job_lease(
                session,
                job_id=second.job_id,
                lease_token=second.lease_token,
                attempt_id=first.attempt_id,
            )
        assert session.scalar(select(1)) == 1


# ---------------------------------------------------------------------------
# Atomic Job set
# ---------------------------------------------------------------------------


def test_create_run_with_step_jobs_creates_complete_set() -> None:
    with SessionLocal() as session:
        result = create_run_with_step_jobs(session, **_batch_kwargs())
    assert result.reused is False
    assert len(result.job_ids) == 3
    assert _counts() == (1, 1, 3)

    with SessionLocal() as session:
        jobs = list(
            session.scalars(
                select(ExecutionJob)
                .where(ExecutionJob.run_id == result.run_id)
                .order_by(ExecutionJob.job_key)
            )
        )
        assert [job.job_key for job in jobs] == ["a", "b", "c"]
        assert [job.id for job in jobs] == list(result.job_ids)


def test_exact_batch_retry_reuses_complete_set() -> None:
    with SessionLocal() as session:
        first = create_run_with_step_jobs(session, **_batch_kwargs())
    with SessionLocal() as session:
        second = create_run_with_step_jobs(session, **_batch_kwargs())
    assert first.reused is False
    assert second.reused is True
    assert second.run_id == first.run_id
    assert second.job_ids == first.job_ids
    assert _counts() == (1, 1, 3)


def test_batch_fingerprint_conflict_does_not_create_duplicate() -> None:
    with SessionLocal() as session:
        create_run_with_step_jobs(session, **_batch_kwargs())
    with SessionLocal() as session:
        with pytest.raises(IdempotencyConflict):
            create_run_with_step_jobs(
                session,
                **_batch_kwargs(specs=_specs(keys=("a", "b", "different"))),
            )
    assert _counts() == (1, 1, 3)


def test_batch_incomplete_job_set_fails_closed() -> None:
    with SessionLocal() as session:
        created = create_run_with_step_jobs(session, **_batch_kwargs())
        job = session.get(ExecutionJob, created.job_ids[0])
        assert job is not None
        session.delete(job)
        session.commit()

    with SessionLocal() as session:
        with pytest.raises(RunIncomplete):
            create_run_with_step_jobs(session, **_batch_kwargs())
    assert _counts() == (1, 1, 2)


def test_concurrent_batch_same_key_different_fingerprints_has_one_winner() -> None:
    barrier = threading.Barrier(2)
    results: list = []
    conflicts: list[IdempotencyConflict] = []

    def create(keys: tuple[str, ...]) -> None:
        try:
            with SessionLocal() as session:
                barrier.wait(timeout=5)
                results.append(
                    create_run_with_step_jobs(
                        session,
                        **_batch_kwargs(specs=_specs(keys=keys)),
                    )
                )
        except IdempotencyConflict as exc:
            conflicts.append(exc)
            assert session.scalar(select(1)) == 1

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(create, (("a", "b", "c"), ("a", "b", "different"))))

    assert len(results) == 1, (results, conflicts)
    assert len(conflicts) == 1
    assert _counts() == (1, 1, 3)


def test_batch_extra_job_is_not_silently_accepted() -> None:
    with SessionLocal() as session:
        created = create_run_with_step_jobs(session, **_batch_kwargs())
        extra = ExecutionJob(
            id="rjob_extra",
            run_id=created.run_id,
            step_id=created.step_id,
            job_key="extra",
            kind="test.job",
            status="queued",
            payload={},
            attempts=0,
            max_attempts=3,
            lease_token=0,
            available_at=utcnow(),
            processed_count=0,
            failed_count=0,
        )
        session.add(extra)
        session.commit()

    with SessionLocal() as session:
        with pytest.raises(RunIncomplete):
            create_run_with_step_jobs(session, **_batch_kwargs())
    assert _counts() == (1, 1, 4)


def test_batch_empty_or_duplicate_job_set_rejected_before_creation() -> None:
    with SessionLocal() as session:
        with pytest.raises(ValueError):
            create_run_with_step_jobs(session, **_batch_kwargs(specs=()))
        with pytest.raises(ValueError):
            create_run_with_step_jobs(
                session,
                **_batch_kwargs(specs=_specs(keys=("a", "a"))),
            )
    assert _counts() == (0, 0, 0)


def test_batch_failure_rolls_back_to_savepoint_and_outer_session_stays_usable() -> None:
    with SessionLocal() as session:
        session.add(RagDataset(name="outer-pending"))
        with pytest.raises(Exception):
            create_run_with_step_jobs(
                session,
                **_batch_kwargs(
                    key=None,
                    specs=(JobSpec(job_key="x" * 65, kind="test.job"),),
                ),
            )
        # A failed nested create must not abort the outer Session.
        assert session.scalar(select(1)) == 1
        session.add(RagDataset(name="outer-after-failure"))
        session.commit()

    with SessionLocal() as session:
        names = set(session.scalars(select(RagDataset.name)).all())
        assert names == {"outer-pending", "outer-after-failure"}
    assert _counts() == (0, 0, 0)


def test_concurrent_batch_same_key_has_one_complete_set() -> None:
    barrier = threading.Barrier(8)
    results: list = []
    errors: list[BaseException] = []

    def create() -> None:
        try:
            with SessionLocal() as session:
                barrier.wait(timeout=5)
                results.append(create_run_with_step_jobs(session, **_batch_kwargs()))
        except BaseException as exc:  # noqa: BLE001 - asserted below
            errors.append(exc)

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda _: create(), range(8)))

    assert not errors, errors
    assert len(results) == 8
    assert len({result.run_id for result in results}) == 1
    assert sum(1 for result in results if not result.reused) == 1
    assert _counts() == (1, 1, 3)


def test_app_git_sha_is_not_part_of_batch_idempotency() -> None:
    with SessionLocal() as session:
        first = create_run_with_step_jobs(
            session, **_batch_kwargs(app_git_sha="a" * 40)
        )
    with SessionLocal() as session:
        second = create_run_with_step_jobs(
            session, **_batch_kwargs(app_git_sha="b" * 40)
        )
    assert second.reused is True
    assert second.run_id == first.run_id


# ---------------------------------------------------------------------------
# Shared UoW
# ---------------------------------------------------------------------------


def test_shared_uow_rollback_removes_execution_aggregate_and_business_row() -> None:
    with SessionLocal() as session:
        session.add(RagDataset(name="will-rollback"))
        created = create_run_with_step_jobs(
            session, **_batch_kwargs(key=None), commit=False
        )
        # Not visible outside the outer transaction yet.
        with SessionLocal() as probe:
            assert probe.get(ExecutionRun, created.run_id) is None
            assert probe.scalar(select(RagDataset).where(RagDataset.name == "will-rollback")) is None
        session.rollback()

    with SessionLocal() as session:
        assert session.scalar(select(func.count()).select_from(ExecutionRun)) == 0
        assert session.scalar(select(func.count()).select_from(RagDataset)) == 0


def test_shared_uow_commit_commits_execution_aggregate_and_business_row() -> None:
    with SessionLocal() as session:
        session.add(RagDataset(name="will-commit"))
        created = create_run_with_step_jobs(
            session, **_batch_kwargs(key=None), commit=False
        )
        session.commit()

    with SessionLocal() as session:
        assert session.get(ExecutionRun, created.run_id) is not None
        assert session.scalar(select(RagDataset).where(RagDataset.name == "will-commit")) is not None
