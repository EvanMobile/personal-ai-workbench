"""M03 RAG domain errors."""

from __future__ import annotations


class RagDomainError(RuntimeError):
    """Base error for M03 dataset/document use cases."""


class DatasetNotFound(RagDomainError):
    """The requested Dataset does not exist."""


class DocumentSetNotFound(RagDomainError):
    """The requested DocumentSet does not exist."""


class DocumentNotFound(RagDomainError):
    """The requested Document does not exist."""


class DocumentSetClosed(RagDomainError):
    """A terminal DocumentSet cannot accept parsed-content writes."""


class DocumentSetStatusInvalid(RagDomainError):
    """A requested DocumentSet status or transition is invalid."""


class PaginationInvalid(RagDomainError):
    """Pagination arguments are outside the supported bounds."""


class DuplicateSourceDocument(RagDomainError):
    """A DocumentSet already has a Document for this Source."""


class BlockOffsetInvalid(RagDomainError):
    """A Block offset does not match its Document canonical text."""


class RagTransactionConflict(RagDomainError):
    """A mutating service was called with unrelated pending Session changes."""
