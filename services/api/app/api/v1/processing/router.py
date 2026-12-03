"""ProcessingResult read API."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.db import get_session
from app.modules.processing import service

router = APIRouter(prefix="/api/v1/knowledge/processing-results", tags=["processing"])


@router.get("")
def list_results(
    run_id: str | None = None,
    session: Session = Depends(get_session),
) -> list[dict[str, Any]]:
    return [service.result_payload(item) for item in service.list_results(session, run_id)]


@router.get("/{result_id}")
def get_result(result_id: str, session: Session = Depends(get_session)) -> dict[str, Any]:
    try:
        return service.result_payload(service.get_result(session, result_id))
    except service.ProcessingResultError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
