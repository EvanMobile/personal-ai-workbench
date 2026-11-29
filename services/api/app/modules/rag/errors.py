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


class SourceError(RagDomainError):
    """Base error for B2 source upload/storage."""


class DatasetNotWritable(SourceError):
    """The Dataset status does not allow new Sources."""


class SourceEmpty(SourceError):
    """The uploaded file is empty."""


class SourceTooLarge(SourceError):
    """The uploaded file exceeds the configured B2 limit."""


class SourceContentInvalid(SourceError):
    """The file signature/content does not match the declared type."""


class SourceUnsupportedType(SourceError):
    """The uploaded file is not PDF or TXT."""


class SourceStorageError(SourceError):
    """The local storage adapter failed."""


class SourcePersistenceError(SourceError):
    """The Source DB row could not be persisted."""


class SourceNotFound(SourceError):
    """The requested Source does not exist."""


class SourceFileMissing(SourceError):
    """A Source row exists but its stored file is missing."""


class SourceHashMismatch(SourceError):
    """The stored file hash does not match the Source row."""
