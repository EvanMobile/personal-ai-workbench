"""Page API: versioned documents generated from Dossiers."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.db import get_session
from app.modules.dossier.service import DossierNotFound
from app.modules.page import service

router = APIRouter(prefix="/api/v1/knowledge/pages", tags=["page"])


class PageCreate(BaseModel):
    dossier_id: str | None = None
    title: str | None = None


class PageVersionSave(BaseModel):
    base_version_id: str | None = None
    content: dict[str, Any] = Field(default_factory=dict)
    origin: Literal["generated", "manual", "mixed"] = "manual"
    note: str | None = None
    created_by: str | None = None
    source_result_ids: list[str] = Field(default_factory=list)


@router.get("")
def list_pages(session: Session = Depends(get_session)) -> list[dict[str, Any]]:
    return service.list_pages(session)


@router.post("")
def create_page(payload: PageCreate, session: Session = Depends(get_session)) -> dict[str, Any]:
    try:
        if payload.dossier_id:
            page = service.create_or_regenerate_page(
                session, payload.dossier_id, payload.title
            )
        else:
            page = service.create_empty_page(session, payload.title)
    except DossierNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return service.page_detail(session, page.id)


@router.get("/{page_id}")
def get_page(page_id: str, session: Session = Depends(get_session)) -> dict[str, Any]:
    try:
        return service.page_detail(session, page_id)
    except service.PageNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{page_id}/regenerate")
def regenerate_page(page_id: str, session: Session = Depends(get_session)) -> dict[str, Any]:
    try:
        detail = service.page_detail(session, page_id)
    except service.PageNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    dossier_id = detail["page"]["dossier_id"]
    if not dossier_id:
        raise HTTPException(status_code=422, detail="Page 没有 Dossier 生成上下文")
    page = service.create_or_regenerate_page(
        session, dossier_id, detail["page"]["title"]
    )
    return service.page_detail(session, page.id)


@router.post("/{page_id}/versions")
def save_page_version(
    page_id: str,
    payload: PageVersionSave,
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    try:
        page = service.save_page_version(
            session,
            page_id,
            base_version_id=payload.base_version_id,
            content=payload.content,
            origin=payload.origin,
            note=payload.note,
            created_by=payload.created_by,
            source_result_ids=payload.source_result_ids,
        )
        return service.page_detail(session, page.id)
    except service.PageNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except service.PageConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.delete("/{page_id}", status_code=204)
def delete_page(page_id: str, session: Session = Depends(get_session)) -> None:
    try:
        service.soft_delete_page(session, page_id)
    except service.PageNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
