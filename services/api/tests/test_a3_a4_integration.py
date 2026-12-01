"""Main-agent cross-check: A3 VerifiedSourceSnapshot -> A4 SourceInput.

Pure unit test; no database, no conftest fixtures, no network.  Run with
``--noconftest`` so the repository's PostgreSQL fixture is never loaded.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from app.modules.rag.models import RagSource
from app.modules.rag.parser_contracts import SourceInput
from app.modules.rag.snapshot import verified_snapshot_from_source
from app.modules.rag.storage import LocalSourceStorage

SOURCE_ID = "rsrc_a3a4_1"
DATASET_ID = "rdst_a3a4_1"
STORAGE_KEY = f"datasets/{DATASET_ID}/sources/{SOURCE_ID}.txt"
ORIGINAL = "第一章\n正文".encode("utf-8")
REPLACEMENT = b"replacement bytes"


def _storage(tmp_path: Path) -> LocalSourceStorage:
    return LocalSourceStorage(tmp_path / "rag-storage")


def _write(storage: LocalSourceStorage, content: bytes) -> Path:
    path = storage._path(STORAGE_KEY)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def _source(content: bytes) -> RagSource:
    return RagSource(
        id=SOURCE_ID,
        dataset_id=DATASET_ID,
        original_filename="book.txt",
        storage_key=STORAGE_KEY,
        media_type="text/plain",
        size_bytes=len(content),
        sha256=hashlib.sha256(content).hexdigest(),
    )


def test_a3_snapshot_is_consumable_by_a4_source_input(tmp_path: Path) -> None:
    storage = _storage(tmp_path)
    _write(storage, ORIGINAL)
    snapshot = verified_snapshot_from_source(
        _source(ORIGINAL), storage, max_bytes=len(ORIGINAL)
    )

    source_input = SourceInput.from_snapshot(
        snapshot, parser_config={"encoding": "utf-8"}
    )

    assert source_input.source_id == snapshot.source_id
    assert source_input.content == snapshot.content == ORIGINAL
    assert source_input.source_sha256 == snapshot.sha256
    assert source_input.size_bytes == snapshot.size_bytes == len(ORIGINAL)
    assert source_input.media_type == snapshot.media_type == "text/plain"
    assert source_input.original_filename == snapshot.original_filename
    assert source_input.parser_config == {"encoding": "utf-8"}
    assert hashlib.sha256(source_input.content).hexdigest() == (
        source_input.source_sha256
    )
    assert snapshot.open().read() == source_input.content


def test_replacement_after_snapshot_does_not_change_parser_input(
    tmp_path: Path,
) -> None:
    storage = _storage(tmp_path)
    path = _write(storage, ORIGINAL)
    snapshot = verified_snapshot_from_source(
        _source(ORIGINAL), storage, max_bytes=len(ORIGINAL)
    )
    source_input = SourceInput.from_snapshot(snapshot)

    path.write_bytes(REPLACEMENT)

    assert source_input.content == ORIGINAL
    assert snapshot.content == ORIGINAL
    assert hashlib.sha256(source_input.content).hexdigest() == (
        source_input.source_sha256
    )
    assert source_input.size_bytes == len(ORIGINAL)
