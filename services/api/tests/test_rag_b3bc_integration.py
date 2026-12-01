"""A3 Snapshot -> A4 SourceInput -> B3-B Preflight -> B3-C TXT Parser.

Pure in-memory/in-temp-file integration test; no database, migrations, network,
or conftest.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from app.modules.rag.models import RagSource
from app.modules.rag.parser_contracts import SourceInput, canonical_text_sha256
from app.modules.rag.parsers.txt import TxtParser
from app.modules.rag.preflight import run_txt_preflight
from app.modules.rag.snapshot import verified_snapshot_from_source
from app.modules.rag.storage import LocalSourceStorage

SOURCE_ID = "rsrc_b3bc"
DATASET_ID = "rdst_b3bc"
STORAGE_KEY = f"datasets/{DATASET_ID}/sources/{SOURCE_ID}.txt"
RAW = "﻿第一章\r\n\r\n正文\r\n".encode("utf-8")


def _source() -> RagSource:
    return RagSource(
        id=SOURCE_ID,
        dataset_id=DATASET_ID,
        original_filename="book.txt",
        storage_key=STORAGE_KEY,
        media_type="text/plain",
        size_bytes=len(RAW),
        sha256=hashlib.sha256(RAW).hexdigest(),
    )


def _storage(tmp_path: Path) -> LocalSourceStorage:
    storage = LocalSourceStorage(tmp_path / "rag-storage")
    path = storage._path(STORAGE_KEY)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(RAW)
    return storage


def test_a3_to_a4_to_preflight_to_txt_parser(tmp_path: Path) -> None:
    storage = _storage(tmp_path)
    snapshot = verified_snapshot_from_source(
        _source(), storage, max_bytes=len(RAW)
    )
    source_input = SourceInput.from_snapshot(
        snapshot, parser_config={"encoding": "utf-8"}
    )

    preflight = run_txt_preflight(source_input)
    assert preflight.allowed is True
    assert preflight.text == "第一章\n\n正文\n"
    assert preflight.bom_removed is True
    assert preflight.newlines_normalized is True

    doc = TxtParser().parse_preflight(source_input, preflight)

    assert doc.source_file_type == "txt"
    assert doc.mime_type == "text/plain"
    assert doc.canonical_text == "第一章\n\n正文\n"
    assert doc.metadata.source_id == SOURCE_ID
    assert doc.metadata.sha256 == snapshot.sha256
    assert doc.metadata.size_bytes == len(RAW)
    assert doc.metadata.page_count is None
    assert doc.metadata.pagination_model == "none"
    assert doc.metadata.canonical_text_sha256 == canonical_text_sha256(
        doc.canonical_text
    )
    assert doc.metadata.parse_fingerprint

    page = doc.pages[0]
    assert page.page_kind == "document"
    assert page.page_number is None
    assert (page.char_start, page.char_end) == (0, len(doc.canonical_text))
    assert page.metadata["bom_removed"] is True
    assert page.metadata["newlines_normalized"] is True
    assert [block.content for block in page.blocks] == ["第一章", "正文"]
    assert [block.ordinal for block in page.blocks] == [1, 2]
    assert all(block.page_no is None for block in doc.to_persisted_blocks())
    assert any(
        warning.code == "CANONICALIZATION_APPLIED"
        for warning in doc.warnings
    )


def test_snapshot_chain_is_not_affected_by_later_file_replacement(
    tmp_path: Path,
) -> None:
    storage = _storage(tmp_path)
    snapshot = verified_snapshot_from_source(
        _source(), storage, max_bytes=len(RAW)
    )
    source_input = SourceInput.from_snapshot(snapshot)

    storage._path(STORAGE_KEY).write_bytes(b"replacement bytes")

    preflight = run_txt_preflight(source_input)
    assert preflight.allowed is True
    doc = TxtParser().parse_preflight(source_input, preflight)
    assert doc.canonical_text == "第一章\n\n正文\n"
    assert doc.metadata.sha256 == snapshot.sha256
