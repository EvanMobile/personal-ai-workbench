"""ProcessingResult service and M05-atomic result persistence."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.execution.models import ExecutionJob, ExecutionRun
from app.modules.execution.results import StepResult
from app.modules.execution.service import finish_job
from app.modules.processing.models import ProcessingResult


class ProcessingResultError(RuntimeError):
    pass


class ProcessingResultConflict(ProcessingResultError):
    pass


def _hash(payload: dict[str, Any], source_refs: list[Any], result_type: str) -> str:
    canonical = json.dumps(
        {"result_type": result_type, "payload": payload, "source_refs": source_refs},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def create_result(
    session: Session,
    *,
    execution_run_id: str,
    execution_job_id: str | None,
    result_key: str,
    payload: dict[str, Any],
    source_refs: list[Any] | None = None,
    result_type: str = "page_content",
) -> ProcessingResult:
    """Insert a result; caller owns the transaction/commit.

    Idempotent on (execution_run_id, result_key). A repeated key with a
    different content hash is a conflict, not a silent overwrite.
    """
    if result_type != "page_content":
        raise ProcessingResultError("首期仅支持 result_type=page_content")
    refs = list(source_refs or [])
    digest = _hash(payload, refs, result_type)
    existing = session.scalar(
        select(ProcessingResult).where(
            ProcessingResult.execution_run_id == execution_run_id,
            ProcessingResult.result_key == result_key,
        )
    )
    if existing is not None:
        if existing.content_hash != digest:
            raise ProcessingResultConflict("result_key 已存在且内容不同")
        return existing

    run = session.get(ExecutionRun, execution_run_id)
    if run is None:
        raise ProcessingResultError("ExecutionRun 不存在")
    if execution_job_id:
        job = session.get(ExecutionJob, execution_job_id)
        if job is None or job.run_id != execution_run_id:
            raise ProcessingResultError("ExecutionJob 不属于指定 Run")

    result = ProcessingResult(
        execution_run_id=execution_run_id,
        execution_job_id=execution_job_id,
        result_key=result_key,
        result_type=result_type,
        payload=payload,
        source_refs=refs,
        content_hash=digest,
    )
    session.add(result)
    session.flush()
    return result


def finish_job_with_results(
    session: Session,
    *,
    job_id: str,
    lease_token: int,
    attempt_id: str,
    step_result: StepResult,
    results: list[dict[str, Any]],
) -> tuple[ExecutionJob, list[ProcessingResult]]:
    """Finish an M05 job and persist successful results atomically.

    Uses ``finish_job(commit=False)`` so execution state and business results
    share the same transaction. No second Runtime is introduced.
    """
    created: list[ProcessingResult] = []
    try:
        job = finish_job(
            session,
            job_id=job_id,
            lease_token=lease_token,
            attempt_id=attempt_id,
            result=step_result,
            commit=False,
        )
        if job.status in {"succeeded", "partial"}:
            for item in results:
                created.append(
                    create_result(
                        session,
                        execution_run_id=job.run_id,
                        execution_job_id=job.id,
                        result_key=item["result_key"],
                        payload=item["payload"],
                        source_refs=item.get("source_refs"),
                        result_type=item.get("result_type", "page_content"),
                    )
                )
        session.commit()
    except Exception:
        session.rollback()
        raise
    return job, created


def list_results(session: Session, run_id: str | None = None) -> list[ProcessingResult]:
    stmt = select(ProcessingResult).order_by(ProcessingResult.created_at.desc())
    if run_id:
        stmt = stmt.where(ProcessingResult.execution_run_id == run_id)
    return list(session.scalars(stmt).all())


def get_result(session: Session, result_id: str) -> ProcessingResult:
    result = session.get(ProcessingResult, result_id)
    if result is None:
        raise ProcessingResultError("ProcessingResult 不存在")
    return result


def result_payload(result: ProcessingResult) -> dict[str, Any]:
    return {
        "id": result.id,
        "execution_run_id": result.execution_run_id,
        "execution_job_id": result.execution_job_id,
        "result_key": result.result_key,
        "result_type": result.result_type,
        "payload": result.payload,
        "source_refs": result.source_refs,
        "content_hash": result.content_hash,
        "created_at": result.created_at.isoformat(),
        "archived_at": result.archived_at.isoformat() if result.archived_at else None,
    }
