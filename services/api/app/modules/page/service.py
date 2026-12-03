"""Page service: versioned rich documents independent of Dossier ownership."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.utils import utcnow
from app.modules.dossier.models import DossierAsset
from app.modules.dossier.service import get_dossier
from app.modules.knowledge.models import KnowledgeAsset
from app.modules.knowledge.service import asset_payload
from app.modules.page.models import Page, PageVersion, PageVersionAsset
from app.modules.processing.models import PageVersionSource, ProcessingResult


class PageNotFound(LookupError):
    pass


class PageConflict(RuntimeError):
    """Optimistic concurrency conflict for PageVersion save."""


def _dossier_assets(session: Session, dossier_id: str) -> list[KnowledgeAsset]:
    ids = list(
        session.scalars(
            select(DossierAsset.asset_id).where(DossierAsset.dossier_id == dossier_id)
        ).all()
    )
    cards = [session.get(KnowledgeAsset, asset_id) for asset_id in ids]
    return [card for card in cards if card is not None]


def _content(session: Session, dossier_id: str, title: str) -> tuple[dict[str, Any], list[str]]:
    cards = _dossier_assets(session, dossier_id)
    grouped: dict[str, list[KnowledgeAsset]] = {}
    for card in cards:
        grouped.setdefault(card.category, []).append(card)
    sections = []
    for heading, group in grouped.items():
        sections.append(
            {
                "heading": heading,
                "body": f"{len(group)} 张已发布 Card",
                "cards": [asset_payload(session, card) for card in group],
            }
        )
    content = {
        "title": title,
        "subtitle": f"由 Dossier 生成 · {len(cards)} 张 Card",
        "sections": sections,
    }
    return content, [card.id for card in cards]


def _content_asset_ids(content: dict[str, Any] | None) -> list[str]:
    ids: list[str] = []
    for section in (content or {}).get("sections", []) or []:
        for card in section.get("cards", []) or []:
            card_id = card.get("id") if isinstance(card, dict) else None
            if isinstance(card_id, str) and card_id not in ids:
                ids.append(card_id)
    return ids


def _page_summary(page: Page) -> dict[str, Any]:
    return {
        "id": page.id,
        "dossier_id": page.dossier_id,
        "title": page.title,
        "version": page.current_version,
        "current_version_id": page.current_version_id,
        "status": page.status,
        "deleted_at": page.deleted_at.isoformat() if page.deleted_at else None,
        "updated_at": page.updated_at.isoformat(),
    }


def _current_version(session: Session, page: Page) -> PageVersion | None:
    if page.current_version_id:
        version = session.get(PageVersion, page.current_version_id)
        if version is not None and version.page_id == page.id:
            return version
    return session.scalar(
        select(PageVersion).where(
            PageVersion.page_id == page.id,
            PageVersion.version == page.current_version,
        )
    )


def _append_assets(
    session: Session,
    version: PageVersion,
    asset_ids: list[str],
    *,
    role: str = "source",
) -> None:
    seen: set[str] = set()
    position = 0
    for asset_id in asset_ids:
        if asset_id in seen:
            continue
        seen.add(asset_id)
        session.add(
            PageVersionAsset(
                page_version_id=version.id,
                asset_id=asset_id,
                role=role,
                position=position,
            )
        )
        position += 1


def list_pages(session: Session) -> list[dict[str, Any]]:
    pages = session.scalars(
        select(Page)
        .where(Page.deleted_at.is_(None))
        .order_by(Page.updated_at.desc())
    ).all()
    result = []
    for page in pages:
        version = _current_version(session, page)
        cover = None
        if version and version.source_asset_ids:
            cover = version.source_asset_ids[0]
        item = _page_summary(page)
        item["cover_asset_id"] = cover
        result.append(item)
    return result


def create_empty_page(session: Session, title: str | None) -> Page:
    """Create a Page with no Dossier; the caller can attach it later."""
    page_title = (title or "Untitled Page")[:200]
    page = Page(dossier_id=None, title=page_title, current_version=1)
    session.add(page)
    session.flush()
    version = PageVersion(
        page_id=page.id,
        version=1,
        content={"title": page_title, "subtitle": "", "sections": []},
        source_asset_ids=[],
        origin="manual",
        created_by=None,
    )
    session.add(version)
    session.flush()
    page.current_version_id = version.id
    session.commit()
    session.refresh(page)
    return page


def create_or_regenerate_page(session: Session, dossier_id: str, title: str | None) -> Page:
    dossier = get_dossier(session, dossier_id)
    page = session.scalar(select(Page).where(Page.dossier_id == dossier.id))
    page_title = (title or dossier.name)[:200]
    previous_version_id: str | None = None
    if page is None:
        page = Page(dossier_id=dossier.id, title=page_title, current_version=1)
        session.add(page)
        session.flush()
        version_number = 1
    else:
        current = _current_version(session, page)
        previous_version_id = current.id if current else None
        page.title = page_title
        page.current_version += 1
        page.updated_at = utcnow()
        version_number = page.current_version

    content, source_ids = _content(session, dossier.id, page_title)
    version = PageVersion(
        page_id=page.id,
        version=version_number,
        content=content,
        source_asset_ids=source_ids,
        origin="generated",
        origin_dossier_id=dossier.id,
        base_version_id=previous_version_id,
    )
    session.add(version)
    session.flush()
    _append_assets(session, version, source_ids)
    page.current_version_id = version.id
    session.commit()
    session.refresh(page)
    return page


def save_page_version(
    session: Session,
    page_id: str,
    *,
    base_version_id: str | None,
    content: dict[str, Any],
    origin: str = "manual",
    note: str | None = None,
    created_by: str | None = None,
    source_result_ids: list[str] | None = None,
) -> Page:
    page = session.scalar(
        select(Page).where(Page.id == page_id).with_for_update()
    )
    if page is None or page.deleted_at is not None:
        raise PageNotFound("Page 不存在")
    current = _current_version(session, page)
    current_id = current.id if current else None
    if base_version_id != current_id:
        raise PageConflict("base_version_id 已过期")

    max_version = session.scalar(
        select(PageVersion.version)
        .where(PageVersion.page_id == page.id)
        .order_by(PageVersion.version.desc())
        .limit(1)
    )
    next_version = int(max_version or 0) + 1
    asset_ids = _content_asset_ids(content)
    version = PageVersion(
        page_id=page.id,
        version=next_version,
        content=content,
        source_asset_ids=asset_ids,
        origin=origin,
        created_by=created_by,
        note=note,
        base_version_id=current_id,
    )
    session.add(version)
    try:
        session.flush()
        _append_assets(session, version, asset_ids)
        for result_id in source_result_ids or []:
            if session.get(ProcessingResult, result_id) is None:
                raise PageNotFound(f"ProcessingResult 不存在: {result_id}")
            session.add(
                PageVersionSource(
                    page_version_id=version.id,
                    processing_result_id=result_id,
                    role="primary",
                )
            )
        page.current_version_id = version.id
        page.current_version = next_version
        page.updated_at = utcnow()
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise PageConflict("PageVersion 并发冲突") from exc
    session.refresh(page)
    return page


def soft_delete_page(session: Session, page_id: str) -> None:
    page = session.get(Page, page_id)
    if page is None:
        raise PageNotFound("Page 不存在")
    page.deleted_at = utcnow()
    page.updated_at = utcnow()
    session.commit()


def page_detail(session: Session, page_id: str) -> dict[str, Any]:
    page = session.get(Page, page_id)
    if page is None or page.deleted_at is not None:
        raise PageNotFound("Page 不存在")
    versions = session.scalars(
        select(PageVersion)
        .where(PageVersion.page_id == page.id)
        .order_by(PageVersion.version.desc())
    ).all()
    current = _current_version(session, page) or (versions[0] if versions else None)
    stale = False
    if current and current.source_asset_ids:
        cards = [session.get(KnowledgeAsset, asset_id) for asset_id in current.source_asset_ids]
        stale = any(card and card.updated_at > current.created_at for card in cards)
    item = _page_summary(page)
    item["stale"] = stale
    return {
        "page": item,
        "current": _version_payload(current) if current else None,
        "versions": [_version_payload(version) for version in versions],
    }


def _version_payload(version: PageVersion) -> dict[str, Any]:
    return {
        "id": version.id,
        "version": version.version,
        "content_json": version.content,
        "source_asset_ids": list(version.source_asset_ids or []),
        "renderer": version.renderer,
        "model": version.model,
        "origin": version.origin,
        "origin_dossier_id": version.origin_dossier_id,
        "created_by": version.created_by,
        "note": version.note,
        "base_version_id": version.base_version_id,
        "created_at": version.created_at.isoformat(),
    }
