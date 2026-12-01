"""M03 services.

Mutating B1 services accept ``commit: bool = True``.

``commit=True`` keeps the owned-transaction style: the service refuses to commit
unrelated pending objects and owns COMMIT/ROLLBACK, matching M05/M06.  Callers
must provide a clean Session per request/job.

``commit=False`` is the shared-UoW mode: the caller owns COMMIT/ROLLBACK and the
service only flushes inside a SAVEPOINT.  Such callers must ensure any pending
Session state belongs to the same Unit of Work, because entering the SAVEPOINT
may flush that pending state; the service never rolls back the outer
transaction.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.modules.rag.errors import RagTransactionConflict


def require_clean_session(session: Session) -> None:
    """Refuse to commit changes that belong to another caller operation.

    Used only by mutating services in ``commit=True`` (service-owned
    transaction) mode.  ``commit=False`` callers own the transaction boundary
    and must ensure unrelated pending state belongs to the same Unit of Work;
    the service intentionally does not call this guard for them.
    """
    if session.new or session.dirty or session.deleted:
        raise RagTransactionConflict(
            "mutating RAG service requires a clean Session; "
            "commit or rollback unrelated changes first"
        )
