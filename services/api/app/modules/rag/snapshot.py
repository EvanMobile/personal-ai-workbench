"""B3-A3 Verified Source Snapshot.

The Parser must consume exactly the bytes that were verified against
``rag_sources.sha256`` / ``rag_sources.size_bytes``.  Reading the source file
twice (verify the final path, then read it again) leaves a TOCTOU window: a
concurrent replacement could make the Parser consume bytes that were never
verified.  This module removes that window by reading the final file *once*,
hashing that same in-memory buffer, comparing it with the Source metadata, and
handing the Parser only the verified buffer.

Lifecycle and memory contract:

* ``VerifiedSourceSnapshot.content`` is an immutable ``bytes`` object.  Later
  replacement of the stored source file cannot mutate it, and the snapshot
  owns no open file handle, lock, or temporary file.
* ``VerifiedSourceSnapshot.open()`` returns a fresh ``io.BytesIO`` over the
  immutable content, so independent readers do not share a cursor.
* One snapshot exists per Source job and is bounded by an explicit
  ``max_bytes`` limit; ``SourceService`` passes ``RAG_MAX_SOURCE_BYTES``
  (default 200 MiB).  The default constant here preserves the previous
  two-argument helper API without allowing an unbounded read.  No additional
  persistence or execution service is introduced.

Empty files are accepted here when the Source metadata is internally
consistent (``size_bytes == 0`` and ``sha256 == SHA256(b"")``).  Rejecting empty
input is a later preflight concern, not an integrity concern.
"""

from __future__ import annotations

import hashlib
import io
import re
from dataclasses import dataclass
from typing import BinaryIO

from app.modules.rag.errors import SourceHashMismatch
from app.modules.rag.models import RagSource
from app.modules.rag.storage import LocalSourceStorage

_SHA256_HEX = re.compile(r"[0-9a-f]{64}")

# Compatibility default for direct helper callers that predate the bounded API.
# Production callers pass the configured RAG_MAX_SOURCE_BYTES explicitly.
DEFAULT_MAX_SNAPSHOT_BYTES = 200 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class VerifiedSourceSnapshot:
    """Immutable, already-verified Source bytes for one Parser job."""

    source_id: str
    dataset_id: str
    storage_key: str
    original_filename: str
    media_type: str
    content: bytes
    sha256: str
    size_bytes: int

    def __post_init__(self) -> None:
        if not self.source_id:
            raise ValueError("source_id must be non-empty")
        if not isinstance(self.content, bytes):
            raise ValueError("content must be bytes")
        if not isinstance(self.size_bytes, int) or self.size_bytes < 0:
            raise ValueError("size_bytes must be a non-negative int")
        if self.size_bytes != len(self.content):
            raise ValueError("size_bytes must equal len(content)")
        if not isinstance(self.sha256, str) or _SHA256_HEX.fullmatch(self.sha256) is None:
            raise ValueError("sha256 must be 64 lowercase hexadecimal characters")
        if hashlib.sha256(self.content).hexdigest() != self.sha256:
            raise ValueError("sha256 must match SHA256(content)")
        for name in (
            "dataset_id",
            "storage_key",
            "original_filename",
            "media_type",
        ):
            value = getattr(self, name)
            if not isinstance(value, str) or not value:
                raise ValueError(f"{name} must be a non-empty string")

    def open(self) -> BinaryIO:
        """Return an independent read stream over the immutable bytes."""

        return io.BytesIO(self.content)


def verified_snapshot_from_source(
    source: RagSource,
    storage: LocalSourceStorage,
    *,
    max_bytes: int = DEFAULT_MAX_SNAPSHOT_BYTES,
) -> VerifiedSourceSnapshot:
    """Read, hash, verify, and freeze one Source file within a hard byte limit.

    ``storage.read_bytes_bounded`` is called exactly once.  It reads at most
    ``max_bytes + 1`` bytes from one open handle and raises ``SourceTooLarge``
    if the actual file exceeds ``max_bytes``; the database ``size_bytes`` is
    not used as the read bound.  The returned bytes are both hashed and handed
    to the Parser.  ``storage.sha256`` / ``storage.size`` are deliberately not
    used: they would re-open the mutable final path.
    """

    content = storage.read_bytes_bounded(
        source.storage_key, max_bytes=max_bytes
    )
    sha256 = hashlib.sha256(content).hexdigest()
    size_bytes = len(content)
    if size_bytes != source.size_bytes or sha256 != source.sha256:
        raise SourceHashMismatch(source.id)
    return VerifiedSourceSnapshot(
        source_id=source.id,
        dataset_id=source.dataset_id,
        storage_key=source.storage_key,
        original_filename=source.original_filename,
        media_type=source.media_type,
        content=content,
        sha256=sha256,
        size_bytes=size_bytes,
    )
