"""M03 DocumentSet service with immutable identity/config and lifecycle updates."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.canonical_json import legacy_json_fingerprint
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
    # Compatibility: config_hash is an existing persisted field.
    return legacy_json_fingerprint(parser_config)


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
        commit: bool = True,
    ) -> DocumentSetDTO:
        """Create a DocumentSet.

        ``commit=True`` keeps the owned-transaction behavior.  ``commit=False``
        lets a shared-UoW caller own COMMIT/ROLLBACK: the insert runs in a
        SAVEPOINT and is only flushed, and unrelated pending Session changes are
        treated as part of that caller's transaction.
        """
        if commit:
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
        if commit:
            session.add(document_set)
            session.commit()
            session.refresh(document_set)
        else:
            with session.begin_nested():
                session.add(document_set)
                session.flush()
        return document_set_dto(document_set)

    @staticmethod
    def get(session: Session, document_set_id: str) -> DocumentSetDTO:
        document_set = session.get(RagDocumentSet, document_set_id)
        if document_set is None:
            raise DocumentSetNotFound(document_set_id)
        return document_set_dto(document_set)

    @staticmethod
    def get_by_parse_run_id(
        session: Session, parse_run_id: str | None
    ) -> DocumentSetDTO | None:
        """Read-only idempotent lookup by ``parse_run_id``.

        Returns ``None`` for a ``None``/missing id so a NULL id can never match
        legacy DocumentSets.  Uniqueness is enforced by the A2 partial unique
        index; before that migration a non-NULL id may match multiple rows and
        the newest row is returned deterministically.
        """
        if parse_run_id is None:
            return None
        document_set = session.scalar(
            select(RagDocumentSet)
            .where(RagDocumentSet.parse_run_id == parse_run_id)
            .order_by(RagDocumentSet.created_at.desc(), RagDocumentSet.id.desc())
        )
        return (
            document_set_dto(document_set) if document_set is not None else None
        )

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
        commit: bool = True,
    ) -> DocumentSetDTO:
        """Update DocumentSet lifecycle state.

        ``commit=False`` flushes the mutation inside a SAVEPOINT and leaves the
        COMMIT/ROLLBACK boundary to the shared-UoW caller.
        """
        if commit:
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

        def apply_mutation() -> None:
            document_set.status = status
            for name, value in counts.items():
                if value is not None:
                    setattr(document_set, name, value)

        if commit:
            apply_mutation()
            session.commit()
            session.refresh(document_set)
        else:
            # Apply the mutation only after the SAVEPOINT is open.  Entering
            # begin_nested() flushes pre-existing pending state; mutating the
            # target before this point could flush it outside the savepoint and
            # defeat the local rollback guarantee.
            with session.begin_nested():
                apply_mutation()
                session.flush()
        return document_set_dto(document_set)
