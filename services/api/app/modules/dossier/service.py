"""Dossier service: organize published cards into topic collections."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.utils import utcnow
from app.modules.dossier.models import Dossier, DossierAsset, DossierResource
from app.modules.knowledge.models import KnowledgeAsset
from app.modules.knowledge.service import asset_payload

RESOURCE_KINDS = {"card", "page", "raw_content", "artifact"}

class DossierNotFound(LookupError):
    pass


def list_dossiers(session: Session) -> list[dict[str, Any]]:
    rows = session.scalars(select(Dossier).order_by(Dossier.updated_at.desc())).all()
    result = []
    for dossier in rows:
        count = len(
            session.scalars(
                select(DossierAsset.asset_id).where(DossierAsset.dossier_id == dossier.id)
            ).all()
        )
        result.append(
            {
                "id": dossier.id,
                "name": dossier.name,
                "description": dossier.description,
                "card_count": count,
                "page_id": _page_id(session, dossier.id),
                "updated_at": dossier.updated_at.isoformat(),
            }
        )
    return result


def _page_id(session: Session, dossier_id: str) -> str | None:
    from app.modules.page.models import Page

    return session.scalar(select(Page.id).where(Page.dossier_id == dossier_id))


def create_dossier(session: Session, name: str, description: str = "") -> Dossier:
    dossier = Dossier(name=name.strip()[:160] or "Untitled dossier", description=description)
    session.add(dossier)
    session.commit()
    session.refresh(dossier)
    return dossier


def get_dossier(session: Session, dossier_id: str) -> Dossier:
    dossier = session.get(Dossier, dossier_id)
    if dossier is None:
        raise DossierNotFound("Dossier 不存在")
    return dossier


def dossier_detail(session: Session, dossier_id: str) -> dict[str, Any]:
    dossier = get_dossier(session, dossier_id)
    asset_ids = list(
        session.scalars(
            select(DossierAsset.asset_id).where(DossierAsset.dossier_id == dossier.id)
        ).all()
    )
    cards = [session.get(KnowledgeAsset, asset_id) for asset_id in asset_ids]
    cards = [card for card in cards if card is not None]
    edges = _edges(cards)
    return {
        "dossier": {
            "id": dossier.id,
            "name": dossier.name,
            "description": dossier.description,
            "updated_at": dossier.updated_at.isoformat(),
        },
        "cards": [asset_payload(session, card) for card in cards],
        "edges": edges,
        "resources": list_resources(session, dossier.id),
    }


def _edges(cards: list[KnowledgeAsset]) -> list[dict[str, str]]:
    tag_map: dict[str, list[str]] = defaultdict(list)
    for card in cards:
        for tag in card.tags or []:
            tag_map[tag].append(card.id)
    edges: list[dict[str, str]] = []
    for tag, ids in tag_map.items():
        if len(ids) < 2:
            continue
        for index, source in enumerate(ids):
            for target in ids[index + 1 :]:
                edges.append({"source": source, "target": target, "reason": f"shared tag: {tag}"})
    return edges


def add_assets(session: Session, dossier_id: str, asset_ids: list[str]) -> None:
    dossier = get_dossier(session, dossier_id)
    for asset_id in asset_ids:
        asset = session.get(KnowledgeAsset, asset_id)
        if asset is None:
            continue
        existing = session.get(DossierAsset, {"dossier_id": dossier.id, "asset_id": asset.id})
        if existing is None:
            session.add(DossierAsset(dossier_id=dossier.id, asset_id=asset.id))
        _ensure_resource(session, dossier.id, "card", asset.id)
    dossier.updated_at = utcnow()
    session.commit()


def remove_asset(session: Session, dossier_id: str, asset_id: str) -> None:
    dossier = get_dossier(session, dossier_id)
    existing = session.get(DossierAsset, {"dossier_id": dossier.id, "asset_id": asset_id})
    if existing is not None:
        session.delete(existing)
    resource = _find_resource(session, dossier.id, "card", asset_id)
    if resource is not None:
        session.delete(resource)
    dossier.updated_at = utcnow()
    session.commit()


def _resource_column(kind: str) -> str:
    if kind == "card":
        return "asset_id"
    if kind == "page":
        return "page_id"
    if kind == "raw_content":
        return "raw_content_id"
    if kind == "artifact":
        return "artifact_id"
    raise ValueError(f"unsupported resource kind: {kind}")


def _find_resource(
    session: Session, dossier_id: str, kind: str, resource_id: str
) -> DossierResource | None:
    column = getattr(DossierResource, _resource_column(kind))
    return session.scalar(
        select(DossierResource).where(
            DossierResource.dossier_id == dossier_id,
            DossierResource.resource_kind == kind,
            column == resource_id,
        )
    )


def _ensure_resource(
    session: Session,
    dossier_id: str,
    kind: str,
    resource_id: str,
    *,
    role: str | None = None,
    position: int = 0,
) -> DossierResource:
    existing = _find_resource(session, dossier_id, kind, resource_id)
    if existing is not None:
        return existing
    resource = DossierResource(
        dossier_id=dossier_id,
        resource_kind=kind,
        role=role,
        position=position,
        **{_resource_column(kind): resource_id},
    )
    session.add(resource)
    session.flush()
    return resource


def _resource_exists(session: Session, kind: str, resource_id: str) -> bool:
    if kind == "card":
        return session.get(KnowledgeAsset, resource_id) is not None
    if kind == "page":
        from app.modules.page.models import Page

        page = session.get(Page, resource_id)
        return page is not None and page.deleted_at is None
    if kind == "raw_content":
        from app.modules.capture.models import RawContent

        return session.get(RawContent, resource_id) is not None
    if kind == "artifact":
        from app.modules.artifact.models import Artifact

        return session.get(Artifact, resource_id) is not None
    return False


def _resource_payload(session: Session, resource: DossierResource) -> dict[str, Any]:
    column = _resource_column(resource.resource_kind)
    resource_id = getattr(resource, column)
    title = None
    status = None
    if resource.resource_kind == "card":
        card = session.get(KnowledgeAsset, resource_id)
        title = card.title if card else None
        status = card.status if card else None
    elif resource.resource_kind == "page":
        from app.modules.page.models import Page

        page = session.get(Page, resource_id)
        title = page.title if page else None
        status = page.status if page else None
    elif resource.resource_kind == "raw_content":
        from app.modules.capture.models import RawContent

        raw = session.get(RawContent, resource_id)
        title = raw.title if raw else None
        status = raw.status if raw else None
    elif resource.resource_kind == "artifact":
        from app.modules.artifact.models import Artifact

        artifact = session.get(Artifact, resource_id)
        title = artifact.purpose if artifact else None
        status = artifact.status if artifact else None
    return {
        "id": resource.id,
        "resource_kind": resource.resource_kind,
        "resource_id": resource_id,
        "title": title,
        "status": status,
        "role": resource.role,
        "position": resource.position,
        "added_at": resource.added_at.isoformat(),
    }


def list_resources(session: Session, dossier_id: str) -> list[dict[str, Any]]:
    get_dossier(session, dossier_id)
    resources = session.scalars(
        select(DossierResource)
        .where(DossierResource.dossier_id == dossier_id)
        .order_by(DossierResource.position, DossierResource.added_at, DossierResource.id)
    ).all()
    return [_resource_payload(session, resource) for resource in resources]


def attach_resource(
    session: Session,
    dossier_id: str,
    *,
    kind: str,
    resource_id: str,
    role: str | None = None,
    position: int = 0,
) -> DossierResource:
    if kind not in RESOURCE_KINDS:
        raise ValueError(f"unsupported resource kind: {kind}")
    if not _resource_exists(session, kind, resource_id):
        raise LookupError(f"{kind} 资源不存在")
    dossier = get_dossier(session, dossier_id)
    resource = _ensure_resource(
        session, dossier.id, kind, resource_id, role=role, position=position
    )
    dossier.updated_at = utcnow()
    session.commit()
    session.refresh(resource)
    return resource


def detach_resource(session: Session, dossier_id: str, kind: str, resource_id: str) -> None:
    if kind not in RESOURCE_KINDS:
        raise ValueError(f"unsupported resource kind: {kind}")
    dossier = get_dossier(session, dossier_id)
    resource = _find_resource(session, dossier.id, kind, resource_id)
    if resource is not None:
        session.delete(resource)
        dossier.updated_at = utcnow()
        session.commit()


def delete_dossier(session: Session, dossier_id: str) -> None:
    """Delete the container and its memberships; never delete resources."""
    dossier = get_dossier(session, dossier_id)
    session.delete(dossier)
    session.commit()
