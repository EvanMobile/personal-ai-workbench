"""M03 DocumentSet service with immutable identity/config and lifecycle updates."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from sqlalchemy.orm import Session

from app.modules.rag.errors import (
    DatasetNotFound,
    DocumentSetNotFound,
    DocumentSetStatusInvalid,
)
from app.modules.rag.models import (
    DOCUMENT_SET_STATUSES,
    RagDataset,
    RagDocumentSet,
)
from app.modules.rag.schemas import DocumentSetDTO, document_set_dto
from app.modules.rag.services import require_clean_session


_ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    "building": frozenset({"building", "ready", "partial", "failed"}),
    "ready": frozenset({"ready"}),
    "partial": frozenset({"partial"}),
    "failed": frozenset({"failed"}),
}


def _config_hash(parser_config: dict[str, Any]) -> str:
    canonical = json.dumps(
        parser_config,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class DocumentSetService:
    @staticmethod
    def create(
        session: Session,
        *,
        dataset_id: str,
        parser_config: dict[str, Any],
        source_set_hash: str,
        parser_id: str | None = None,
        parser_version: str | None = None,
        parse_run_id: str | None = None,
        supersedes_document_set_id: str | None = None,
    ) -> DocumentSetDTO:
        require_clean_session(session)
        if session.get(RagDataset, dataset_id) is None:
            raise DatasetNotFound(dataset_id)
        if supersedes_document_set_id is not None:
            previous = session.get(RagDocumentSet, supersedes_document_set_id)
            if previous is None or previous.dataset_id != dataset_id:
                raise ValueError(
                    "superseded DocumentSet must exist in the same Dataset"
                )

        document_set = RagDocumentSet(
            dataset_id=dataset_id,
            supersedes_document_set_id=supersedes_document_set_id,
            parse_run_id=parse_run_id,
            parser_id=parser_id,
            parser_version=parser_version,
            parser_config=dict(parser_config),
            config_hash=_config_hash(dict(parser_config)),
            source_set_hash=source_set_hash,
            status="building",
        )
        session.add(document_set)
        session.commit()
        session.refresh(document_set)
        return document_set_dto(document_set)

    @staticmethod
    def get(session: Session, document_set_id: str) -> DocumentSetDTO:
        document_set = session.get(RagDocumentSet, document_set_id)
        if document_set is None:
            raise DocumentSetNotFound(document_set_id)
        return document_set_dto(document_set)

    @staticmethod
    def mark_status(
        session: Session,
        document_set_id: str,
        *,
        status: str,
        source_count: int | None = None,
        document_count: int | None = None,
        block_count: int | None = None,
        failed_source_count: int | None = None,
    ) -> DocumentSetDTO:
        require_clean_session(session)
        document_set = session.get(RagDocumentSet, document_set_id)
        if document_set is None:
            raise DocumentSetNotFound(document_set_id)
        if status not in DOCUMENT_SET_STATUSES:
            raise DocumentSetStatusInvalid(status)
        allowed = _ALLOWED_TRANSITIONS.get(document_set.status, frozenset())
        if status not in allowed:
            raise DocumentSetStatusInvalid(
                f"cannot transition DocumentSet from "
                f"{document_set.status!r} to {status!r}"
            )

        counts = {
            "source_count": source_count,
            "document_count": document_count,
            "block_count": block_count,
            "failed_source_count": failed_source_count,
        }
        for name, value in counts.items():
            if value is not None and value < 0:
                raise DocumentSetStatusInvalid(f"{name} must be non-negative")

        document_set.status = status
        for name, value in counts.items():
            if value is not None:
                setattr(document_set, name, value)
        session.commit()
        session.refresh(document_set)
        return document_set_dto(document_set)
