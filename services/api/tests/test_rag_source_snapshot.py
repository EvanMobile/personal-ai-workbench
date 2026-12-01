"""B3-A3 Verified Source Snapshot unit tests.

Pure unit tests: no database, no conftest fixtures, no network.  Every storage
read and hash computation uses real files and the real LocalSourceStorage.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from app.modules.rag.errors import (
    SourceFileMissing,
    SourceHashMismatch,
    SourceNotFound,
    SourceStorageError,
    SourceTooLarge,
)
from app.modules.rag.models import RagSource
from app.modules.rag.services.sources import SourceService
from app.modules.rag.snapshot import (
    VerifiedSourceSnapshot,
    verified_snapshot_from_source,
)
from app.modules.rag.storage import LocalSourceStorage

SOURCE_ID = "rsrc_snapshot_1"
DATASET_ID = "rdst_snapshot_1"
STORAGE_KEY = f"datasets/{DATASET_ID}/sources/{SOURCE_ID}.txt"
CONTENT = b"snapshot content\nwith two lines\n"
OTHER_CONTENT = b"replaced content!\n"


def _storage(tmp_path: Path) -> LocalSourceStorage:
    return LocalSourceStorage(tmp_path / "rag-storage")


def _write(storage: LocalSourceStorage, content: bytes) -> Path:
    path = storage._path(STORAGE_KEY)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def _source(
    *,
    content: bytes = CONTENT,
    sha256: str | None = None,
    size_bytes: int | None = None,
) -> RagSource:
    return RagSource(
        id=SOURCE_ID,
        dataset_id=DATASET_ID,
        original_filename="book.txt",
        storage_key=STORAGE_KEY,
        media_type="text/plain",
        size_bytes=len(content) if size_bytes is None else size_bytes,
        sha256=hashlib.sha256(content).hexdigest() if sha256 is None else sha256,
    )


class _FakeSession:
    """Minimal lookup-only Session stand-in for the service API test."""

    def __init__(self, source: RagSource | None) -> None:
        self._source = source

    def get(self, model, ident):
        if model is RagSource and self._source is not None and ident == self._source.id:
            return self._source
        return None


def test_successful_snapshot_captures_content_and_identity(tmp_path: Path) -> None:
    storage = _storage(tmp_path)
    _write(storage, CONTENT)
    source = _source()

    snapshot = verified_snapshot_from_source(source, storage)

    assert isinstance(snapshot, VerifiedSourceSnapshot)
    assert snapshot.source_id == SOURCE_ID
    assert snapshot.dataset_id == DATASET_ID
    assert snapshot.storage_key == STORAGE_KEY
    assert snapshot.original_filename == "book.txt"
    assert snapshot.media_type == "text/plain"
    assert snapshot.content == CONTENT
    assert snapshot.size_bytes == len(CONTENT)
    assert snapshot.sha256 == hashlib.sha256(CONTENT).hexdigest()
    # Required invariants: hash and length are derived from the same bytes.
    assert hashlib.sha256(snapshot.content).hexdigest() == snapshot.sha256
    assert len(snapshot.content) == snapshot.size_bytes


def test_sha_and_size_metadata_mismatch_raise(tmp_path: Path) -> None:
    storage = _storage(tmp_path)
    _write(storage, CONTENT)

    bad_sha = _source(sha256="0" * 64)
    with pytest.raises(SourceHashMismatch):
        verified_snapshot_from_source(bad_sha, storage)

    bad_size = _source(size_bytes=len(CONTENT) + 1)
    with pytest.raises(SourceHashMismatch):
        verified_snapshot_from_source(bad_size, storage)


def test_missing_file_raises_source_file_missing(tmp_path: Path) -> None:
    storage = _storage(tmp_path)
    source = _source()

    with pytest.raises(SourceFileMissing):
        verified_snapshot_from_source(source, storage)


def test_empty_file_with_consistent_metadata_is_valid(tmp_path: Path) -> None:
    storage = _storage(tmp_path)
    _write(storage, b"")
    source = _source(content=b"")

    snapshot = verified_snapshot_from_source(source, storage)

    assert snapshot.content == b""
    assert snapshot.size_bytes == 0
    assert snapshot.sha256 == hashlib.sha256(b"").hexdigest()


def test_snapshot_is_immutable_after_source_file_replacement(tmp_path: Path) -> None:
    storage = _storage(tmp_path)
    path = _write(storage, CONTENT)
    snapshot = verified_snapshot_from_source(_source(), storage)

    path.write_bytes(OTHER_CONTENT)

    assert snapshot.content == CONTENT
    assert snapshot.sha256 == hashlib.sha256(CONTENT).hexdigest()
    assert snapshot.size_bytes == len(CONTENT)


def test_replacement_before_snapshot_is_not_accepted(tmp_path: Path) -> None:
    storage = _storage(tmp_path)
    path = _write(storage, CONTENT)
    # Same source row metadata, but the file changed before verification.
    path.write_bytes(OTHER_CONTENT)

    with pytest.raises(SourceHashMismatch):
        verified_snapshot_from_source(_source(), storage)

    # Restore the verified bytes: a subsequent snapshot succeeds.
    path.write_bytes(CONTENT)
    snapshot = verified_snapshot_from_source(_source(), storage)
    assert snapshot.content == CONTENT


def test_read_failure_then_recovery_leaves_no_partial_state(tmp_path: Path) -> None:
    storage = _storage(tmp_path)
    path = storage._path(STORAGE_KEY)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.mkdir()

    with pytest.raises(SourceStorageError):
        verified_snapshot_from_source(_source(), storage)

    path.rmdir()
    path.write_bytes(CONTENT)

    snapshot = verified_snapshot_from_source(_source(), storage)
    assert snapshot.content == CONTENT
    assert snapshot.sha256 == hashlib.sha256(CONTENT).hexdigest()


def test_service_lookup_missing_and_existing(tmp_path: Path) -> None:
    storage = _storage(tmp_path)
    service = SourceService(storage, max_source_bytes=1024)

    with pytest.raises(SourceNotFound):
        service.open_verified_snapshot(_FakeSession(None), SOURCE_ID)

    _write(storage, CONTENT)
    snapshot = service.open_verified_snapshot(
        _FakeSession(_source()), SOURCE_ID
    )
    assert snapshot.content == CONTENT
    assert snapshot.source_id == SOURCE_ID


def test_service_rejects_source_above_snapshot_memory_limit(
    tmp_path: Path,
) -> None:
    storage = _storage(tmp_path)
    _write(storage, CONTENT)
    service = SourceService(storage, max_source_bytes=len(CONTENT) - 1)

    with pytest.raises(SourceTooLarge):
        service.open_verified_snapshot(_FakeSession(_source()), SOURCE_ID)


def test_snapshot_rejects_content_hash_mismatch() -> None:
    with pytest.raises(ValueError, match="sha256 must match SHA256"):
        VerifiedSourceSnapshot(
            source_id=SOURCE_ID,
            dataset_id=DATASET_ID,
            storage_key=STORAGE_KEY,
            original_filename="book.txt",
            media_type="text/plain",
            content=CONTENT,
            sha256="0" * 64,
            size_bytes=len(CONTENT),
        )


def test_open_returns_independent_streams(tmp_path: Path) -> None:
    storage = _storage(tmp_path)
    _write(storage, CONTENT)
    snapshot = verified_snapshot_from_source(_source(), storage)

    first = snapshot.open()
    second = snapshot.open()
    try:
        assert first.read() == snapshot.content
        # ``second`` was opened before ``first`` was consumed and still starts
        # at offset 0, proving the streams do not share a cursor.
        assert second.read() == snapshot.content
        first.seek(0)
        assert first.read(3) == CONTENT[:3]
        second.seek(0)
        assert second.read(3) == CONTENT[:3]
    finally:
        first.close()
        second.close()


def test_read_bytes_bounded_exact_limit_and_over_limit(tmp_path: Path) -> None:
    storage = _storage(tmp_path)
    _write(storage, CONTENT)

    assert storage.read_bytes_bounded(
        STORAGE_KEY, max_bytes=len(CONTENT)
    ) == CONTENT

    with pytest.raises(SourceTooLarge):
        storage.read_bytes_bounded(
            STORAGE_KEY, max_bytes=len(CONTENT) - 1
        )


def test_actual_file_exactly_at_limit_succeeds(tmp_path: Path) -> None:
    storage = _storage(tmp_path)
    content = b"x" * 10
    _write(storage, content)

    snapshot = verified_snapshot_from_source(
        _source(content=content), storage, max_bytes=10
    )

    assert snapshot.content == content
    assert snapshot.size_bytes == 10
    assert snapshot.sha256 == hashlib.sha256(content).hexdigest()


def test_actual_file_one_byte_over_limit_fails(tmp_path: Path) -> None:
    storage = _storage(tmp_path)
    content = b"x" * 11
    _write(storage, content)

    with pytest.raises(SourceTooLarge):
        verified_snapshot_from_source(
            _source(content=content), storage, max_bytes=10
        )


def test_db_size_below_limit_but_actual_file_over_limit_fails(
    tmp_path: Path,
) -> None:
    storage = _storage(tmp_path)
    _write(storage, b"x" * 11)
    # The DB row says five bytes; the actual file is eleven bytes.
    source = _source(content=b"x" * 5)

    with pytest.raises(SourceTooLarge):
        verified_snapshot_from_source(source, storage, max_bytes=10)


def test_service_enforces_actual_limit_when_db_size_is_smaller(
    tmp_path: Path,
) -> None:
    storage = _storage(tmp_path)
    _write(storage, b"x" * 11)
    source = _source(content=b"x" * 5)
    service = SourceService(storage, max_source_bytes=10)

    with pytest.raises(SourceTooLarge):
        service.open_verified_snapshot(_FakeSession(source), SOURCE_ID)


def test_over_limit_does_not_produce_snapshot_and_recovers(
    tmp_path: Path,
) -> None:
    storage = _storage(tmp_path)
    _write(storage, b"x" * 11)

    result = None
    with pytest.raises(SourceTooLarge):
        result = verified_snapshot_from_source(
            _source(content=b"x" * 11), storage, max_bytes=10
        )
    assert result is None

    # Replacing with exact-limit content and matching metadata succeeds; no
    # partial snapshot state survives the failed bounded read.
    valid = b"x" * 10
    _write(storage, valid)
    snapshot = verified_snapshot_from_source(
        _source(content=valid), storage, max_bytes=10
    )
    assert snapshot.content == valid
    assert snapshot.size_bytes == 10
    assert snapshot.sha256 == hashlib.sha256(valid).hexdigest()


def test_snapshot_uses_bounded_read_not_full_read_or_rehash(
    tmp_path: Path,
) -> None:
    class _BoundedOnlyStorage(LocalSourceStorage):
        def read_bytes(self, storage_key: str) -> bytes:  # pragma: no cover
            raise AssertionError("snapshot must not use full read_bytes()")

        def sha256(self, storage_key: str) -> str:  # pragma: no cover
            raise AssertionError("snapshot must not re-open for sha256()")

        def size(self, storage_key: str) -> int:  # pragma: no cover
            raise AssertionError("snapshot must not re-stat via size()")

    storage = _BoundedOnlyStorage(tmp_path / "rag-storage")
    _write(storage, CONTENT)

    snapshot = verified_snapshot_from_source(
        _source(), storage, max_bytes=len(CONTENT)
    )

    assert snapshot.content == CONTENT
    assert snapshot.size_bytes == len(CONTENT)
    assert snapshot.sha256 == hashlib.sha256(CONTENT).hexdigest()
