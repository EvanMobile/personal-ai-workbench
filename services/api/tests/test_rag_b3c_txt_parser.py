"""B3-C TXT Parser pure-unit tests.

Run with ``--noconftest`` only; no database, migrations, network, or conftest.
"""

from __future__ import annotations

import dataclasses
import hashlib

import pytest

from app.modules.rag.parser_contracts import (
    IR_VERSION,
    ParserError,
    SourceInput,
    canonical_text_sha256,
    parse_fingerprint,
    parser_config_hash,
)
from app.modules.rag.parser_warnings import WARNING_CODES
from app.modules.rag.parsers.txt import (
    TXT_CANONICALIZATION_VERSION,
    TxtParser,
)
from app.modules.rag.preflight import run_txt_preflight


def _source(
    content: bytes,
    *,
    filename: str = "book.txt",
    media_type: str = "text/plain",
    parser_config: dict | None = None,
) -> SourceInput:
    return SourceInput(
        source_id="rsrc_txt",
        content=content,
        source_sha256=hashlib.sha256(content).hexdigest(),
        size_bytes=len(content),
        media_type=media_type,
        original_filename=filename,
        parser_config=parser_config or {},
    )


def _parse(content: bytes, **kwargs) -> tuple[SourceInput, object]:
    source = _source(content, **kwargs)
    return source, TxtParser().parse(source)


def _assert_document_invariants(doc) -> None:
    assert doc.ir_version == IR_VERSION
    assert doc.source_file_type == "txt"
    assert doc.mime_type == "text/plain"
    assert len(doc.pages) == 1
    page = doc.pages[0]
    assert page.page_kind == "document"
    assert page.page_number is None
    assert page.char_start == 0
    assert page.char_end == len(doc.canonical_text)
    assert page.rotation == 0
    assert page.width_pt is None
    assert page.height_pt is None
    assert page.printed_page_label is None
    assert page.parse_status == "succeeded"
    assert all(block.page_no is None for block in doc.to_persisted_blocks())
    assert doc.metadata.page_count is None
    assert doc.metadata.pagination_model == "none"
    for expected_ordinal, block in enumerate(page.blocks, start=1):
        assert block.ordinal == expected_ordinal
        assert block.type == "text"
        assert block.content
        assert block.char_start >= 0
        assert block.char_end > block.char_start
        assert block.char_end <= len(doc.canonical_text)
        assert (
            doc.canonical_text[block.char_start : block.char_end]
            == block.content
        )
    starts = [block.char_start for block in page.blocks]
    assert starts == sorted(starts)


def test_single_paragraph_becomes_one_text_block() -> None:
    source, doc = _parse(b"hello world")

    _assert_document_invariants(doc)
    assert doc.canonical_text == "hello world"
    assert len(doc.pages[0].blocks) == 1
    block = doc.pages[0].blocks[0]
    assert (block.char_start, block.char_end) == (0, 11)
    assert block.content == "hello world"
    assert doc.metadata.source_id == source.source_id
    assert doc.metadata.original_filename == "book.txt"
    assert doc.metadata.size_bytes == len(source.content)
    assert doc.metadata.sha256 == source.source_sha256
    assert doc.metadata.canonical_text_sha256 == canonical_text_sha256(
        doc.canonical_text
    )
    assert doc.metadata.parser_id == "txt"
    assert doc.metadata.parser_version == "1"
    assert doc.metadata.canonicalization_version == (
        TXT_CANONICALIZATION_VERSION
    )
    assert doc.metadata.page_count is None
    assert doc.metadata.pagination_model == "none"
    assert doc.metadata.text_layer_present is True
    assert doc.metadata.parser_config_hash == parser_config_hash(
        dict(run_txt_preflight(source).effective_parser_config)
    )
    assert doc.metadata.parse_fingerprint == parse_fingerprint(
        source_sha256=source.source_sha256,
        parser_id="txt",
        parser_version="1",
        parser_config_hash=doc.metadata.parser_config_hash,
        canonicalization_version=TXT_CANONICALIZATION_VERSION,
    )


def test_multiple_blank_line_paragraphs_become_multiple_blocks() -> None:
    _, doc = _parse(b"alpha\n\nbeta\n\ngamma")

    _assert_document_invariants(doc)
    assert doc.canonical_text == "alpha\n\nbeta\n\ngamma"
    blocks = doc.pages[0].blocks
    assert [block.content for block in blocks] == ["alpha", "beta", "gamma"]
    assert [block.ordinal for block in blocks] == [1, 2, 3]
    assert (blocks[0].char_start, blocks[0].char_end) == (0, 5)
    assert (blocks[1].char_start, blocks[1].char_end) == (7, 11)
    assert (blocks[2].char_start, blocks[2].char_end) == (13, 18)


def test_leading_and_trailing_blank_lines_are_unowned_gaps() -> None:
    _, doc = _parse(b"\n\nalpha\n\n\nbeta\n\n")

    _assert_document_invariants(doc)
    assert doc.canonical_text == "\n\nalpha\n\n\nbeta\n\n"
    blocks = doc.pages[0].blocks
    assert [block.content for block in blocks] == ["alpha", "beta"]
    assert blocks[0].char_start == 2
    assert blocks[0].char_end == 7
    assert blocks[1].char_start == 10
    assert blocks[1].char_end == 14


def test_multiline_paragraph_keeps_internal_newline() -> None:
    _, doc = _parse(b"a\nb\n\nc")

    _assert_document_invariants(doc)
    blocks = doc.pages[0].blocks
    assert [block.content for block in blocks] == ["a\nb", "c"]
    assert blocks[0].char_end == 3
    assert blocks[1].char_start == 5


def test_crlf_is_normalized_and_offsets_use_normalized_text() -> None:
    _, doc = _parse(b"a\r\nb\r\n\r\nc\r\n")

    _assert_document_invariants(doc)
    assert doc.canonical_text == "a\nb\n\nc\n"
    blocks = doc.pages[0].blocks
    assert [block.content for block in blocks] == ["a\nb", "c"]
    assert doc.pages[0].metadata["newlines_normalized"] is True
    assert any(
        warning.code == "CANONICALIZATION_APPLIED"
        for warning in doc.warnings
    )


def test_utf8_bom_is_stripped_and_recorded() -> None:
    _, doc = _parse(b"\xef\xbb\xbfhello")

    _assert_document_invariants(doc)
    assert doc.canonical_text == "hello"
    assert doc.pages[0].metadata["bom_removed"] is True
    assert doc.pages[0].metadata["encoding"] == "utf-8"
    assert doc.warnings[0].code == "CANONICALIZATION_APPLIED"


def test_chinese_and_emoji_use_code_point_offsets() -> None:
    text = "第一章\n正文\n\nA😀B"
    _, doc = _parse(text.encode("utf-8"))

    _assert_document_invariants(doc)
    assert doc.canonical_text == text
    blocks = doc.pages[0].blocks
    assert [block.content for block in blocks] == ["第一章\n正文", "A😀B"]
    # Code points, not UTF-8 bytes: "第一章\n正文" is 6 code points.
    assert blocks[0].char_start == 0
    assert blocks[0].char_end == 6
    assert blocks[1].char_start == 8
    assert blocks[1].char_end == 11
    assert len("A😀B") == 3


def test_trailing_newline_is_not_claimed_by_the_block() -> None:
    _, doc = _parse(b"a\n")

    _assert_document_invariants(doc)
    assert doc.canonical_text == "a\n"
    block = doc.pages[0].blocks[0]
    assert (block.char_start, block.char_end) == (0, 1)
    assert block.content == "a"
    assert doc.pages[0].char_end == 2


def test_empty_whitespace_and_invalid_text_raise_parser_errors() -> None:
    for content, expected_code in (
        (b"", "TEXT_EMPTY"),
        (b" \n\t\r\n", "TEXT_EMPTY"),
        (b"abc\xff", "TEXT_ENCODING_ERROR"),
        (b"abc\x00def", "PARSER_UNSUPPORTED"),
    ):
        with pytest.raises(ParserError) as exc_info:
            TxtParser().parse(_source(content))
        assert exc_info.value.code == expected_code


def test_unsupported_file_type_raises_parser_error() -> None:
    with pytest.raises(ParserError) as exc_info:
        TxtParser().parse(
            _source(b"hello", filename="book.pdf", media_type="application/pdf")
        )
    assert exc_info.value.code == "PARSER_UNSUPPORTED"


def test_warning_codes_are_registered_and_severity_is_info() -> None:
    _, doc = _parse(b"\xef\xbb\xbfa\r\nb")
    assert doc.warnings
    for warning in doc.warnings:
        assert warning.code in WARNING_CODES
        assert warning.severity == "info"


def test_parse_preflight_reuses_the_preflight_result() -> None:
    source = _source(b"alpha\n\nbeta")
    preflight = run_txt_preflight(source)
    assert preflight.allowed is True
    doc = TxtParser().parse_preflight(source, preflight)
    assert doc.canonical_text == "alpha\n\nbeta"
    assert [block.content for block in doc.pages[0].blocks] == [
        "alpha",
        "beta",
    ]


def test_parse_preflight_rejects_a_result_from_another_source() -> None:
    first = _source(b"alpha")
    second = _source(b"beta")
    preflight = run_txt_preflight(first)

    with pytest.raises(ParserError) as exc_info:
        TxtParser().parse_preflight(second, preflight)
    assert exc_info.value.code == "PARSER_UNSUPPORTED"


def test_parse_preflight_rejects_every_source_metadata_mismatch() -> None:
    source = _source(b"alpha")
    preflight = run_txt_preflight(source)

    changes = (
        ("source_id", "rsrc_other"),
        ("source_sha256", "0" * 64),
        ("size_bytes", source.size_bytes + 1),
        ("media_type", "application/pdf"),
        ("original_filename", "other.pdf"),
    )
    for field, value in changes:
        bad = dataclasses.replace(preflight, **{field: value})
        with pytest.raises(ParserError) as exc_info:
            TxtParser().parse_preflight(source, bad)
        assert exc_info.value.code == "PARSER_UNSUPPORTED"


def test_parse_preflight_rejects_source_config_mismatch() -> None:
    source = _source(b"alpha")
    preflight = run_txt_preflight(source)
    bad_source = dataclasses.replace(
        source, parser_config={"encodnig": "utf-8"}
    )

    with pytest.raises(ParserError) as exc_info:
        TxtParser().parse_preflight(bad_source, preflight)
    assert exc_info.value.code == "PARSER_UNSUPPORTED"


def test_parse_preflight_rejects_preflight_config_mismatch() -> None:
    source = _source(b"alpha")
    preflight = run_txt_preflight(source)
    bad_preflight = dataclasses.replace(
        preflight,
        effective_parser_config={
            **preflight.effective_parser_config,
            "encoding": "latin-1",
        },
    )

    with pytest.raises(ParserError) as exc_info:
        TxtParser().parse_preflight(source, bad_preflight)
    assert exc_info.value.code == "PARSER_UNSUPPORTED"


def test_parser_does_not_claim_a_physical_page() -> None:
    _, doc = _parse(b"one\n\ntwo")
    page = doc.pages[0]
    assert page.page_kind == "document"
    assert page.page_number is None
    persisted = doc.to_persisted_blocks()
    assert len(persisted) == 2
    assert all(block.page_no is None for block in persisted)
