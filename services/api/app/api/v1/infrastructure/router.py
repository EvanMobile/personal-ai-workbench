"""Infrastructure Control endpoints."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException

from app.modules.infrastructure.service import (
    OperationConflict,
    get_infrastructure_controller,
)

router = APIRouter(prefix="/api/v1/infrastructure", tags=["infrastructure"])


@router.get("/status")
async def infrastructure_status() -> dict:
    return await get_infrastructure_controller().status()


@router.post("/actions/{action}", status_code=202)
async def infrastructure_action(action: Literal["start", "stop", "restart"]) -> dict:
    try:
        return await get_infrastructure_controller().start_action(action)
    except OperationConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/operations/current")
async def infrastructure_current_operation() -> dict | None:
    return get_infrastructure_controller().current_operation()
