"""M03 services.

Mutating B1 services own their commit/rollback boundary, matching the existing
M05/M06 service style.  Callers must provide a clean Session per request/job;
a service refuses to commit unrelated pending objects already in the Session.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.modules.rag.errors import RagTransactionConflict


def require_clean_session(session: Session) -> None:
    """Refuse to commit changes that belong to another caller operation."""
    if session.new or session.dirty or session.deleted:
        raise RagTransactionConflict(
            "mutating RAG service requires a clean Session; "
            "commit or rollback unrelated changes first"
        )
