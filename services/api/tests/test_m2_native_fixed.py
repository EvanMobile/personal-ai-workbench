"""M2 Native Fixed chunking tests (pure unit, no database)."""

from __future__ import annotations

import pytest

from app.modules.rag.chunking import (
    CharacterLengthCounter,
    ChunkingConfig,
    ChunkingRequest,
    NativeFixedChunker,
    SourceBlock,
    actual_overlap_length,
    content_hash,
    shared_source_ranges,
)
from app.modules.rag.parser_contracts import (
    CanonicalBlock,
    CanonicalDocument,
    CanonicalPage,
    DocumentMetadata,
    canonical_text_sha256,
    parse_fingerprint,
    parser_config_hash,
)

SOURCE_SHA = "a" * 64


def _block(
    block_id: str,
    ordinal: int,
    text: str,
    start: int,
    *,
    page_no: int | None = None,
    block_type: str = "text",
    heading_path: tuple[str, ...] = (),
) -> SourceBlock:
    return SourceBlock(
        block_id=block_id,
        ordinal=ordinal,
        block_type=block_type,
        text=text,
        page_no=page_no,
        char_start=start,
        char_end=start + len(text),
        heading_path=heading_path,
    )


def _request(
    text: str,
    blocks: tuple[SourceBlock, ...],
    *,
    chunk_size: int,
    overlap: int = 0,
) -> ChunkingRequest:
    config = ChunkingConfig(
        chunk_size=chunk_size, overlap=overlap, algorithm="fixed"
    )
    return ChunkingRequest(
        document_id="rdoc_m2",
        document_set_id="rdset_m2",
        canonical_text=text,
        blocks=blocks,
        algorithm="fixed",
        config=config,
        length_counter=CharacterLengthCounter(),
    )


def _metadata(text: str, page_count: int | None, pagination: str) -> DocumentMetadata:
    config_hash = parser_config_hash({"kind": "m2-fixture"})
    return DocumentMetadata(
        source_id="rsrc_m2",
        original_filename="sample.txt",
        size_bytes=len(text.encode("utf-8")),
        sha256=SOURCE_SHA,
        parser_id="fixture",
        parser_version="1",
        canonicalization_version="1",
        page_count=page_count,
        pagination_model=pagination,
        canonical_text_sha256=canonical_text_sha256(text),
        parser_config_hash=config_hash,
        parse_fingerprint=parse_fingerprint(
            source_sha256=SOURCE_SHA,
            parser_id="fixture",
            parser_version="1",
            parser_config_hash=config_hash,
            canonicalization_version="1",
        ),
        text_layer_present=True,
    )


def _pdf_document() -> CanonicalDocument:
    text = "abc\ndef"
    page1 = CanonicalPage(
        page_number=1,
        page_kind="physical",
        char_start=0,
        char_end=3,
        parse_status="succeeded",
        blocks=[
            CanonicalBlock(
                ordinal=1,
                type="text",
                content="abc",
                char_start=0,
                char_end=3,
            )
        ],
    )
    page2 = CanonicalPage(
        page_number=2,
        page_kind="physical",
        char_start=4,
        char_end=7,
        parse_status="succeeded",
        blocks=[
            CanonicalBlock(
                ordinal=2,
                type="text",
                content="def",
                char_start=4,
                char_end=7,
            )
        ],
    )
    return CanonicalDocument(
        ir_version="1.0.0",
        source_file_type="pdf",
        mime_type="application/pdf",
        metadata=_metadata(text, 2, "physical_pages"),
        canonical_text=text,
        pages=[page1, page2],
    )


def _assert_invariants(text: str, result) -> None:
    assert [chunk.ordinal for chunk in result.chunks] == list(
        range(1, len(result.chunks) + 1)
    )
    assert result.stats.total_chunks == len(result.chunks)
    assert result.stats.length_count_total == sum(
        chunk.length_count for chunk in result.chunks
    )
    for chunk in result.chunks:
        assert chunk.char_range_mode == "exact"
        assert text[chunk.char_start : chunk.char_end] == chunk.text
        assert chunk.content_hash == content_hash(chunk.text)
        assert chunk.char_count == len(chunk.text)
        assert chunk.byte_size == len(chunk.text.encode("utf-8"))
        assert chunk.length_count == len(chunk.text)
        assert chunk.block_ids == tuple(
            span.block_id for span in chunk.source_spans
        )
        for span in chunk.source_spans:
            assert span.document_id == chunk.document_id
            assert text[span.char_start : span.char_end] == chunk.text[
                span.chunk_char_start : span.chunk_char_end
            ]


def test_short_text_is_one_exact_chunk() -> None:
    text = "hello world"
    result = NativeFixedChunker().chunk(
        _request(text, (_block("b1", 1, text, 0),), chunk_size=100)
    )

    _assert_invariants(text, result)
    assert len(result.chunks) == 1
    chunk = result.chunks[0]
    assert (chunk.char_start, chunk.char_end) == (0, len(text))
    assert chunk.text == text
    assert chunk.block_ids == ("b1",)
    assert chunk.content_type == "text"
    assert chunk.page_start is None and chunk.page_end is None


def test_long_text_overlap_and_ordinal_continuity() -> None:
    text = "abcdefghijklmnopqrst"
    result = NativeFixedChunker().chunk(
        _request(
            text,
            (_block("b1", 1, text, 0),),
            chunk_size=8,
            overlap=2,
        )
    )

    _assert_invariants(text, result)
    assert [chunk.text for chunk in result.chunks] == [
        "abcdefgh",
        "ghijklmn",
        "mnopqrst",
    ]
    assert [chunk.ordinal for chunk in result.chunks] == [1, 2, 3]
    assert shared_source_ranges(result.chunks[0], result.chunks[1]) == (
        (6, 8),
    )
    assert actual_overlap_length(
        result.chunks[0],
        result.chunks[1],
        text,
        CharacterLengthCounter(),
    ) == 2


def test_zero_overlap_has_no_shared_source_ranges() -> None:
    text = "abcdefgh"
    result = NativeFixedChunker().chunk(
        _request(text, (_block("b1", 1, text, 0),), chunk_size=4)
    )

    _assert_invariants(text, result)
    assert len(result.chunks) == 2
    assert shared_source_ranges(result.chunks[0], result.chunks[1]) == ()
    assert actual_overlap_length(
        result.chunks[0],
        result.chunks[1],
        text,
        CharacterLengthCounter(),
    ) == 0


def test_chunk_size_equal_to_text_length_is_one_chunk() -> None:
    text = "abcdef"
    result = NativeFixedChunker().chunk(
        _request(text, (_block("b1", 1, text, 0),), chunk_size=6)
    )
    assert len(result.chunks) == 1
    assert result.chunks[0].text == text


def test_unicode_and_emoji_use_code_point_counts() -> None:
    text = "第一章😀ABC"
    result = NativeFixedChunker().chunk(
        _request(text, (_block("b1", 1, text, 0),), chunk_size=3)
    )

    _assert_invariants(text, result)
    assert [chunk.text for chunk in result.chunks] == ["第一章", "😀AB", "C"]
    assert [chunk.char_count for chunk in result.chunks] == [3, 3, 1]
    assert result.chunks[0].byte_size > result.chunks[0].char_count


def test_multiple_blocks_are_traced_by_source_spans() -> None:
    text = "abcdef"
    blocks = (
        _block("b1", 1, "abc", 0),
        _block("b2", 2, "def", 3),
    )
    result = NativeFixedChunker().chunk(
        _request(text, blocks, chunk_size=4)
    )

    _assert_invariants(text, result)
    first, second = result.chunks
    assert first.text == "abcd"
    assert first.block_ids == ("b1", "b2")
    assert [(s.block_id, s.char_start, s.char_end, s.chunk_char_start, s.chunk_char_end) for s in first.source_spans] == [
        ("b1", 0, 3, 0, 3),
        ("b2", 3, 4, 3, 4),
    ]
    assert second.text == "ef"
    assert second.block_ids == ("b2",)


def test_whitespace_separator_is_a_chunk_gap_not_a_fake_span() -> None:
    text = "abc\n\ndef"
    blocks = (
        _block("b1", 1, "abc", 0),
        _block("b2", 2, "def", 5),
    )
    result = NativeFixedChunker().chunk(
        _request(text, blocks, chunk_size=len(text))
    )

    _assert_invariants(text, result)
    assert len(result.chunks) == 1
    chunk = result.chunks[0]
    assert chunk.text == text
    assert [span.block_id for span in chunk.source_spans] == ["b1", "b2"]
    # The two newlines are a chunk-local gap, not a Source Span.
    assert chunk.source_spans[0].chunk_char_end == 3
    assert chunk.source_spans[1].chunk_char_start == 5


def test_empty_and_whitespace_only_text_produce_no_chunks() -> None:
    for text in ("", " \n\t\r\n"):
        result = NativeFixedChunker().chunk(
            _request(text, (), chunk_size=4)
        )
        assert result.chunks == ()
        assert result.stats.total_chunks == 0
        assert result.stats.length_count_total == 0


def test_no_blocks_keeps_exact_text_but_no_fake_source_spans() -> None:
    text = "abcdef"
    result = NativeFixedChunker().chunk(
        _request(text, (), chunk_size=3)
    )

    _assert_invariants(text, result)
    assert [chunk.text for chunk in result.chunks] == ["abc", "def"]
    for chunk in result.chunks:
        assert chunk.source_spans == ()
        assert chunk.block_ids == ()
        assert chunk.content_type == "unknown"


def test_empty_block_does_not_create_a_source_span() -> None:
    text = "abc"
    blocks = (
        _block("empty", 1, "", 0),
        _block("b2", 2, "abc", 0),
    )
    result = NativeFixedChunker().chunk(
        _request(text, blocks, chunk_size=3)
    )

    _assert_invariants(text, result)
    assert result.chunks[0].block_ids == ("b2",)
    assert result.chunks[0].source_spans[0].block_id == "b2"


def test_code_block_content_type_is_preserved() -> None:
    text = "x = 1"
    result = NativeFixedChunker().chunk(
        _request(
            text,
            (_block("code", 1, text, 0, block_type="code"),),
            chunk_size=len(text),
        )
    )
    assert result.chunks[0].content_type == "code"


def test_multi_page_source_spans_and_separator_gap() -> None:
    document = _pdf_document()
    config = ChunkingConfig(chunk_size=5, overlap=0, algorithm="fixed")
    request = ChunkingRequest.from_document(
        document_id="rdoc_pdf",
        document_set_id="rdset_pdf",
        document=document,
        config=config,
        length_counter=CharacterLengthCounter(),
        block_ids={1: "b1", 2: "b2"},
    )
    result = NativeFixedChunker().chunk(request)

    _assert_invariants(document.canonical_text, result)
    first, second = result.chunks
    assert first.text == "abc\nd"
    assert first.page_start == 1 and first.page_end == 2
    assert [
        (span.block_id, span.page_no, span.char_start, span.char_end)
        for span in first.source_spans
    ] == [("b1", 1, 0, 3), ("b2", 2, 4, 5)]
    assert first.source_spans[0].chunk_char_end == 3
    assert first.source_spans[1].chunk_char_start == 4
    assert second.text == "ef"
    assert second.page_start == 2 and second.page_end == 2


def test_config_hash_is_deterministic_and_config_sensitive() -> None:
    text = "abcdef"
    block = _block("b1", 1, text, 0)
    first = NativeFixedChunker().chunk(
        _request(text, (block,), chunk_size=3)
    )
    second = NativeFixedChunker().chunk(
        _request(text, (block,), chunk_size=3)
    )
    different = NativeFixedChunker().chunk(
        _request(text, (block,), chunk_size=4, overlap=1)
    )

    assert first.config_hash == second.config_hash
    assert first.config_hash != different.config_hash
    assert first.provider_id == "native"
    assert first.strategy == "fixed"
    assert first.length_unit == "character"
    assert first.tokenizer_id is None


def test_invalid_request_block_range_is_rejected() -> None:
    with pytest.raises(ValueError):
        _request(
            "abc",
            (
                SourceBlock(
                    block_id="b1",
                    ordinal=1,
                    block_type="text",
                    text="abc",
                    page_no=None,
                    char_start=0,
                    char_end=4,
                ),
            ),
            chunk_size=2,
        )
