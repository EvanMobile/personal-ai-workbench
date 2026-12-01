"""Real TXT Parser -> CanonicalDocument -> M2 Native Fixed chunking.

Pure in-memory integration; no database, migrations, or network.
"""

from __future__ import annotations

import hashlib

from app.modules.rag.chunking import (
    CharacterLengthCounter,
    ChunkingConfig,
    ChunkingRequest,
    NativeFixedChunker,
)
from app.modules.rag.parser_contracts import ParserError, SourceInput
from app.modules.rag.parsers.txt import TxtParser


def _source(content: bytes) -> SourceInput:
    return SourceInput(
        source_id="rsrc_m2_integration",
        content=content,
        source_sha256=hashlib.sha256(content).hexdigest(),
        size_bytes=len(content),
        media_type="text/plain",
        original_filename="book.txt",
        parser_config={"encoding": "utf-8"},
    )


def test_txt_parser_to_canonical_document_to_native_chunks() -> None:
    content = "第一章\n\n正文内容\n\nEnd".encode("utf-8")
    document = TxtParser().parse(_source(content))

    config = ChunkingConfig(
        chunk_size=4, overlap=1, algorithm="fixed", length_unit="character"
    )
    request = ChunkingRequest.from_document(
        document_id="rdoc_m2_integration",
        document_set_id="rdset_m2_integration",
        document=document,
        config=config,
        length_counter=CharacterLengthCounter(),
        block_ids={1: "rblk_1", 2: "rblk_2", 3: "rblk_3"},
    )
    result = NativeFixedChunker().chunk(request)

    assert result.provider_id == "native"
    assert result.strategy == "fixed"
    assert result.length_unit == "character"
    assert result.chunks
    assert [chunk.ordinal for chunk in result.chunks] == list(
        range(1, len(result.chunks) + 1)
    )
    for chunk in result.chunks:
        assert document.canonical_text[chunk.char_start : chunk.char_end] == (
            chunk.text
        )
        assert chunk.char_count == len(chunk.text)
        assert chunk.byte_size == len(chunk.text.encode("utf-8"))
        assert chunk.page_start is None
        assert chunk.page_end is None
        assert chunk.content_type in {"text", "mixed", "unknown"}
        for span in chunk.source_spans:
            assert span.page_no is None
            assert span.block_id.startswith("rblk_")
            assert document.canonical_text[
                span.char_start : span.char_end
            ] == chunk.text[
                span.chunk_char_start : span.chunk_char_end
            ]

    all_block_ids = {
        span.block_id
        for chunk in result.chunks
        for span in chunk.source_spans
    }
    assert all_block_ids == {"rblk_1", "rblk_2", "rblk_3"}


def test_txt_parser_rejects_empty_text_before_chunking() -> None:
    try:
        TxtParser().parse(_source(b" \n\t"))
    except ParserError as exc:
        assert exc.code == "TEXT_EMPTY"
    else:  # pragma: no cover - parser must reject
        raise AssertionError("TXT parser accepted whitespace-only text")
