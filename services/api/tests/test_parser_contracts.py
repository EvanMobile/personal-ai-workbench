"""Pure-unit tests for the A0 v1.0.1 Canonical Parser IR (B3-A4).

Run with ``--noconftest`` only; the repository ``tests/conftest.py`` drops and
rebuilds the PostgreSQL test schema and is intentionally bypassed here:

    ./.venv/bin/pytest --noconftest -q tests/test_parser_contracts.py

These tests never open a database or import an A3/Parser implementation.
"""

from __future__ import annotations

import dataclasses
import hashlib
import inspect
import io
import json
import sys
from dataclasses import dataclass
from typing import Any

import pytest

from app.core.canonical_json import fingerprint
from app.modules.rag.parser_contracts import (
    CanonicalBlock,
    CanonicalDocument,
    CanonicalPage,
    DocumentMetadata,
    ParsedBlock,
    ParseWarning,
    Parser,
    ParserError,
    SourceInput,
    canonical_text_sha256,
    parse_fingerprint,
    parser_config_hash,
)
from app.modules.rag.parser_warnings import WARNING_CODES

SOURCE_SHA = "a" * 64
FILE_SHA = "b" * 64


# ---------------------------------------------------------------------------
# Builders
# ---------------------------------------------------------------------------


def _config() -> dict[str, Any]:
    return {"encoding": "utf-8", "kind": "fixture"}


def _metadata(
    text: str,
    *,
    page_count: int | None,
    pagination_model: str,
    parser_id: str = "fixture",
    parser_version: str = "1",
    canonicalization_version: str = "1",
    config: dict[str, Any] | None = None,
) -> DocumentMetadata:
    effective_config = _config() if config is None else config
    config_hash = parser_config_hash(effective_config)
    return DocumentMetadata(
        source_id="rsrc_fixture",
        original_filename="sample.pdf",
        size_bytes=6,
        sha256=FILE_SHA,
        parser_id=parser_id,
        parser_version=parser_version,
        canonicalization_version=canonicalization_version,
        page_count=page_count,
        pagination_model=pagination_model,
        canonical_text_sha256=canonical_text_sha256(text),
        parser_config_hash=config_hash,
        parse_fingerprint=parse_fingerprint(
            source_sha256=FILE_SHA,
            parser_id=parser_id,
            parser_version=parser_version,
            parser_config_hash=config_hash,
            canonicalization_version=canonicalization_version,
        ),
        text_layer_present=True,
    )


def _pdf_metadata(text: str, page_count: int) -> DocumentMetadata:
    return _metadata(
        text, page_count=page_count, pagination_model="physical_pages"
    )


def _txt_metadata(text: str, *, parser_id: str = "txt") -> DocumentMetadata:
    return _metadata(
        text,
        page_count=None,
        pagination_model="none",
        parser_id=parser_id,
    )


def _pdf_document() -> CanonicalDocument:
    text = "Title\nBody\nSecond"
    pages = [
        CanonicalPage(
            page_number=1,
            page_kind="physical",
            char_start=0,
            char_end=10,
            parse_status="succeeded",
            printed_page_label="1",
            width_pt=595.276,
            height_pt=841.89,
            rotation=0,
            metadata={"separator_after": True},
            blocks=[
                CanonicalBlock(
                    ordinal=1,
                    type="heading",
                    content="Title",
                    char_start=0,
                    char_end=5,
                    heading_path=["Title"],
                    bbox=(72.0, 72.0, 200.0, 92.0),
                    metadata={"font_size": 18.0, "raw_block_type": "0"},
                ),
                CanonicalBlock(
                    ordinal=2,
                    type="text",
                    content="Body",
                    char_start=6,
                    char_end=10,
                    heading_path=["Title"],
                    bbox=(72.0, 100.0, 300.0, 120.0),
                ),
            ],
        ),
        CanonicalPage(
            page_number=2,
            page_kind="physical",
            char_start=11,
            char_end=17,
            parse_status="succeeded",
            printed_page_label="2",
            width_pt=595.276,
            height_pt=841.89,
            rotation=0,
            blocks=[
                CanonicalBlock(
                    ordinal=3,
                    type="text",
                    content="Second",
                    char_start=11,
                    char_end=17,
                )
            ],
        ),
    ]
    return CanonicalDocument(
        ir_version="1.0.0",
        source_file_type="pdf",
        mime_type="application/pdf",
        metadata=_pdf_metadata(text, 2),
        canonical_text=text,
        pages=pages,
    )


def _txt_document() -> CanonicalDocument:
    text = "第一章\n正文"
    page = CanonicalPage(
        page_number=None,
        page_kind="document",
        char_start=0,
        char_end=len(text),
        parse_status="succeeded",
        blocks=[
            CanonicalBlock(
                ordinal=1,
                type="heading",
                content="第一章",
                char_start=0,
                char_end=3,
                heading_path=["第一章"],
                metadata={"heading_candidate": True},
            ),
            CanonicalBlock(
                ordinal=2,
                type="text",
                content="正文",
                char_start=4,
                char_end=6,
                heading_path=["第一章"],
            ),
        ],
    )
    return CanonicalDocument(
        ir_version="1.0.0",
        source_file_type="txt",
        mime_type="text/plain",
        metadata=_txt_metadata(text),
        canonical_text=text,
        pages=[page],
    )


def _logical_document(
    blocks: list[CanonicalBlock], text: str = "abcdef"
) -> CanonicalDocument:
    page = CanonicalPage(
        page_number=None,
        page_kind="document",
        char_start=0,
        char_end=len(text),
        parse_status="succeeded",
        blocks=blocks,
    )
    return CanonicalDocument(
        ir_version="1.0.0",
        source_file_type="txt",
        mime_type="text/plain",
        metadata=_txt_metadata(text),
        canonical_text=text,
        pages=[page],
    )


def _pdf_from_ranges(
    text: str, ranges: list[tuple[int, int]]
) -> CanonicalDocument:
    pages = [
        CanonicalPage(
            page_number=index,
            page_kind="physical",
            char_start=start,
            char_end=end,
            parse_status="succeeded",
        )
        for index, (start, end) in enumerate(ranges, start=1)
    ]
    return CanonicalDocument(
        ir_version="1.0.0",
        source_file_type="pdf",
        mime_type="application/pdf",
        metadata=_pdf_metadata(text, len(pages)),
        canonical_text=text,
        pages=pages,
    )


def _block(
    ordinal: int,
    content: str,
    char_start: int,
    char_end: int,
) -> CanonicalBlock:
    return CanonicalBlock(
        ordinal=ordinal,
        type="text",
        content=content,
        char_start=char_start,
        char_end=char_end,
    )


# ---------------------------------------------------------------------------
# Contract shape
# ---------------------------------------------------------------------------


def test_parser_contract_has_no_parser_library_leak() -> None:
    assert "pymupdf" not in sys.modules
    with pytest.raises(TypeError):
        Parser()  # type: ignore[abstract]
    assert dataclasses.is_dataclass(SourceInput)
    assert dataclasses.is_dataclass(CanonicalDocument)
    assert "block_id" not in {
        field.name for field in dataclasses.fields(ParsedBlock)
    }
    # SourceInput consumes A3 structurally and must not import A3.
    assert "app.modules.rag.snapshot" not in inspect.getsource(
        sys.modules[SourceInput.__module__]
    )


def test_valid_pdf_document_is_accepted_and_json_serializable() -> None:
    doc = _pdf_document()
    assert [block.ordinal for block in doc.to_persisted_blocks()] == [1, 2, 3]
    # Nested IR round-trips through the ordinary JSON data model.
    payload = json.dumps(dataclasses.asdict(doc), ensure_ascii=False)
    restored = json.loads(payload)
    assert restored["ir_version"] == "1.0.0"
    assert restored["pages"][0]["blocks"][0]["type"] == "heading"
    assert restored["pages"][0]["char_end"] == 10
    assert restored["pages"][1]["char_start"] == 11


def test_valid_txt_logical_page_and_projection_page_no_none() -> None:
    doc = _txt_document()
    page = doc.pages[0]
    assert page.page_number is None
    assert page.page_kind == "document"
    assert page.char_start == 0
    assert page.char_end == len(doc.canonical_text) == 6
    assert doc.metadata.page_count is None
    assert doc.metadata.pagination_model == "none"
    persisted = doc.to_persisted_blocks()
    assert [block.page_no for block in persisted] == [None, None]
    assert [block.text for block in persisted] == ["第一章", "正文"]


def test_empty_txt_document_is_accepted_as_one_empty_logical_page() -> None:
    """A0 defines ``succeeded`` as strict text decoding success.

    An empty TXT decodes successfully; emptiness is a preflight/parser
    concern, not an IR contradiction.  The logical page is ``[0, 0)``.
    """

    text = ""
    page = CanonicalPage(
        page_number=None,
        page_kind="document",
        char_start=0,
        char_end=0,
        parse_status="succeeded",
    )
    doc = CanonicalDocument(
        ir_version="1.0.0",
        source_file_type="txt",
        mime_type="text/plain",
        metadata=_txt_metadata(text),
        canonical_text=text,
        pages=[page],
    )
    assert doc.pages[0].char_start == doc.pages[0].char_end == 0
    assert doc.pages[0].blocks == []
    assert doc.to_persisted_blocks() == ()


def test_single_empty_pdf_page_is_accepted() -> None:
    text = ""
    page = CanonicalPage(
        page_number=1,
        page_kind="physical",
        char_start=0,
        char_end=0,
        parse_status="empty",
    )
    doc = CanonicalDocument(
        ir_version="1.0.0",
        source_file_type="pdf",
        mime_type="application/pdf",
        metadata=_pdf_metadata(text, 1),
        canonical_text=text,
        pages=[page],
    )
    assert doc.pages[0].parse_status == "empty"
    assert doc.to_persisted_blocks() == ()


# ---------------------------------------------------------------------------
# Ordinal contract
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "ordinals",
    [
        [(1, "ab", 0, 2), (3, "cd", 2, 4)],  # gap
        [(2, "ab", 0, 2), (3, "cd", 2, 4)],  # does not start at 1
        [(1, "ab", 0, 2), (1, "cd", 2, 4)],  # duplicate
    ],
)
def test_block_ordinals_are_document_global_continuous(
    ordinals: list[tuple[int, str, int, int]],
) -> None:
    blocks = [_block(*item) for item in ordinals]
    with pytest.raises(ValueError, match="ordinal"):
        _logical_document(blocks)


def test_block_ordinal_order_follows_canonical_text_order() -> None:
    # Ordinals 1, 2 are continuous but ordinal 1 appears after ordinal 2 in
    # canonical text order, which the contract forbids.
    blocks = [
        _block(1, "cd", 2, 4),
        _block(2, "ab", 0, 2),
    ]
    with pytest.raises(ValueError, match="canonical text order"):
        _logical_document(blocks)


# ---------------------------------------------------------------------------
# Page / Block relation
# ---------------------------------------------------------------------------


def test_block_outside_parent_page_is_rejected() -> None:
    text = "abcdef"
    page = CanonicalPage(
        page_number=1,
        page_kind="physical",
        char_start=0,
        char_end=6,
        parse_status="succeeded",
        blocks=[_block(1, "abcdefg", 0, 7)],
    )
    with pytest.raises(ValueError, match="outside its parent page"):
        CanonicalDocument(
            ir_version="1.0.0",
            source_file_type="pdf",
            mime_type="application/pdf",
            metadata=_pdf_metadata(text, 1),
            canonical_text=text,
            pages=[page],
        )


def test_block_on_non_succeeded_page_is_rejected() -> None:
    with pytest.raises(ValueError, match="must not contain blocks"):
        CanonicalPage(
            page_number=1,
            page_kind="physical",
            char_start=0,
            char_end=0,
            parse_status="empty",
            blocks=[_block(1, "a", 0, 1)],
        )


# ---------------------------------------------------------------------------
# Character range contract
# ---------------------------------------------------------------------------


def test_negative_and_inverted_ranges_are_rejected() -> None:
    with pytest.raises(ValueError, match="char_start must be >= 0"):
        _block(1, "a", -1, 0)
    with pytest.raises(ValueError, match="char_end must be >= char_start"):
        _block(1, "a", 2, 1)
    with pytest.raises(ValueError, match="char_start must be >= 0"):
        CanonicalPage(
            page_number=1,
            page_kind="physical",
            char_start=-1,
            char_end=0,
            parse_status="succeeded",
        )


def test_page_range_exceeding_canonical_text_is_rejected() -> None:
    with pytest.raises(ValueError, match="exceeds canonical text"):
        _pdf_from_ranges("abcdef", [(0, 7)])


def test_last_page_must_cover_end_of_canonical_text() -> None:
    with pytest.raises(ValueError, match="last physical page"):
        _pdf_from_ranges("abcdef", [(0, 5)])


def test_first_page_must_start_at_zero() -> None:
    with pytest.raises(ValueError, match="first physical page"):
        _pdf_from_ranges("abcdef", [(1, 6)])


def test_half_open_ranges_and_exact_block_slices() -> None:
    doc = _pdf_document()
    text = doc.canonical_text
    for block in doc.to_persisted_blocks():
        assert block.text == text[block.char_start : block.char_end]
    # Half-open: index 5 (the separator position) is not in [0, 5).
    assert text[0:5] == "Title"
    assert text[5] == "\n"
    assert text[10] == "\n"
    assert text[11:17] == "Second"


def test_block_content_mismatch_is_rejected() -> None:
    with pytest.raises(ValueError, match="does not match"):
        _logical_document([_block(1, "Abcd", 0, 4)], text="abcdef")


def test_block_content_length_must_match_range() -> None:
    with pytest.raises(ValueError, match="content length"):
        _block(1, "ab", 0, 3)


# ---------------------------------------------------------------------------
# Physical page separator contract
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "ranges", "match"),
    [
        # Page 2 starts at the same offset as page 1 ends (no separator).
        ("abcdefghij", [(0, 5), (5, 10)], "exactly one character"),
        # Exactly one gap character, but it is not a newline.
        ("abcdeXfghij", [(0, 5), (6, 11)], "exactly one"),
        # Two gap characters (both newlines); more than one separator.
        ("abcde\n\nfghij", [(0, 5), (7, 12)], "exactly one character"),
        # Leading gap character before the first page.
        ("\nabc", [(1, 4)], "first physical page"),
        # Trailing gap character after the only page.
        ("abcdef\n", [(0, 6)], "last physical page"),
    ],
)
def test_physical_page_separator_errors_are_rejected(
    text: str, ranges: list[tuple[int, int]], match: str
) -> None:
    with pytest.raises(ValueError, match=match):
        _pdf_from_ranges(text, ranges)


def test_physical_separator_belongs_to_document_not_page_or_block() -> None:
    doc = _pdf_document()
    text = doc.canonical_text
    # The only inter-page separator sits between page 1 and page 2.
    separator_index = doc.pages[0].char_end
    assert separator_index == doc.pages[1].char_start - 1
    assert text[separator_index] == "\n"
    for page in doc.pages:
        assert not (page.char_start <= separator_index < page.char_end)
    for block in doc.to_persisted_blocks():
        assert not (block.char_start <= separator_index < block.char_end)


# ---------------------------------------------------------------------------
# Unicode code-point offsets
# ---------------------------------------------------------------------------


def test_code_point_offsets_for_chinese_and_emoji() -> None:
    text = "你好😀世界"
    assert len(text) == 5  # code points
    assert len(text.encode("utf-8")) == 16  # bytes: not used as offsets
    page = CanonicalPage(
        page_number=None,
        page_kind="document",
        char_start=0,
        char_end=len(text),
        parse_status="succeeded",
        blocks=[
            _block(1, "你好", 0, 2),
            _block(2, "😀", 2, 3),
            _block(3, "世界", 3, 5),
        ],
    )
    doc = CanonicalDocument(
        ir_version="1.0.0",
        source_file_type="txt",
        mime_type="text/plain",
        metadata=_txt_metadata(text),
        canonical_text=text,
        pages=[page],
    )
    assert doc.canonical_text[2:3] == "😀"
    assert [block.text for block in doc.to_persisted_blocks()] == [
        "你好",
        "😀",
        "世界",
    ]


def test_utf8_byte_offsets_are_rejected() -> None:
    # "你好" is 2 code points but 6 UTF-8 bytes.  A byte-derived end offset
    # cannot be a valid CanonicalBlock range.
    with pytest.raises(ValueError, match="content length"):
        _block(1, "你好", 0, 6)


# ---------------------------------------------------------------------------
# Warnings registry
# ---------------------------------------------------------------------------


def test_warning_registry_accepts_registered_codes() -> None:
    warning = ParseWarning(code="PAGE_EMPTY", message="page has no text")
    assert warning.code in WARNING_CODES
    assert warning.severity == "warning"
    assert ParseWarning.for_code("PAGE_NO_TEXT_LAYER", "no layer").severity == (
        "warning"
    )
    assert ParseWarning.for_code("PAGE_PARSE_FAILED", "failed").severity == "error"


def test_warning_rejects_unknown_code_and_bad_severity() -> None:
    with pytest.raises(ValueError, match="unregistered warning code"):
        ParseWarning(code="NOT_A_CODE", message="x")
    with pytest.raises(ValueError, match="severity"):
        ParseWarning(code="PAGE_EMPTY", message="x", severity="critical")
    with pytest.raises(ValueError, match="message"):
        ParseWarning(code="PAGE_EMPTY", message="")


def test_warning_page_number_must_be_positive() -> None:
    with pytest.raises(ValueError, match="page_number"):
        ParseWarning(code="PAGE_EMPTY", message="x", page_number=0)


# ---------------------------------------------------------------------------
# SourceInput / A3 structural compatibility
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _A3SnapshotLike:
    """Mirror of the completed A3 snapshot fields; intentionally not imported."""

    source_id: str
    dataset_id: str
    storage_key: str
    original_filename: str
    media_type: str
    content: bytes
    sha256: str
    size_bytes: int

    def open(self) -> io.BytesIO:
        return io.BytesIO(self.content)


def _snapshot() -> _A3SnapshotLike:
    content = b"%PDF-1.4\nfixture"
    return _A3SnapshotLike(
        source_id="rsrc_snapshot",
        dataset_id="rdst_snapshot",
        storage_key="datasets/rdst/sources/rsrc.pdf",
        original_filename="sample.pdf",
        media_type="application/pdf",
        content=content,
        sha256=hashlib.sha256(content).hexdigest(),
        size_bytes=len(content),
    )


def test_source_input_from_snapshot_reads_a3_sha256() -> None:
    snapshot = _snapshot()
    source = SourceInput.from_snapshot(snapshot)
    assert source.source_id == snapshot.source_id
    assert source.content == snapshot.content
    assert source.size_bytes == snapshot.size_bytes
    assert source.media_type == snapshot.media_type
    assert source.original_filename == snapshot.original_filename
    assert source.source_sha256 == snapshot.sha256
    assert source.parser_config == {}
    # Structural access only: the parser contract must not import A3.  Inspect
    # the module source rather than global sys.modules, which other test
    # modules in the same pytest session may populate.
    assert "app.modules.rag.snapshot" not in inspect.getsource(
        sys.modules[SourceInput.__module__]
    )


def test_source_input_from_snapshot_accepts_parser_config_override() -> None:
    source = SourceInput.from_snapshot(
        _snapshot(), parser_config={"encoding": "utf-8"}
    )
    assert source.parser_config == {"encoding": "utf-8"}


def test_source_input_validates_bytes_size_and_hash() -> None:
    content = b"hello"
    good_hash = hashlib.sha256(content).hexdigest()
    with pytest.raises(ValueError, match="content must be bytes"):
        SourceInput(
            source_id="rsrc",
            content="hello",  # type: ignore[arg-type]
            source_sha256=good_hash,
            size_bytes=5,
            media_type="text/plain",
            original_filename="a.txt",
        )
    with pytest.raises(ValueError, match="size_bytes must equal"):
        SourceInput(
            source_id="rsrc",
            content=content,
            source_sha256=good_hash,
            size_bytes=6,
            media_type="text/plain",
            original_filename="a.txt",
        )
    with pytest.raises(ValueError, match="source_sha256"):
        SourceInput(
            source_id="rsrc",
            content=content,
            source_sha256=good_hash.upper(),
            size_bytes=5,
            media_type="text/plain",
            original_filename="a.txt",
        )


# ---------------------------------------------------------------------------
# Persistence projection compatibility
# ---------------------------------------------------------------------------


def test_parsed_block_constructor_is_unchanged_and_validated() -> None:
    expected_fields = {
        "ordinal",
        "block_type",
        "text",
        "page_no",
        "char_start",
        "char_end",
        "heading_path",
        "bbox",
        "metadata",
    }
    assert {field.name for field in dataclasses.fields(ParsedBlock)} == (
        expected_fields
    )
    block = ParsedBlock(
        ordinal=1,
        block_type="text",
        text="ab",
        page_no=1,
        char_start=0,
        char_end=2,
        heading_path=["h"],
        bbox=(0.0, 0.0, 1.0, 1.0),
        metadata={"k": "v"},
    )
    assert block.text == "ab"
    with pytest.raises(ValueError, match="unsupported block_type"):
        ParsedBlock(
            ordinal=1,
            block_type="paragraph",  # type: ignore[arg-type]
            text="x",
            page_no=None,
            char_start=0,
            char_end=1,
        )
    with pytest.raises(ValueError, match="char_end"):
        ParsedBlock(
            ordinal=1,
            block_type="text",
            text="x",
            page_no=None,
            char_start=1,
            char_end=0,
        )


def test_to_persisted_blocks_sets_physical_and_logical_page_no() -> None:
    pdf_blocks = _pdf_document().to_persisted_blocks()
    assert [block.page_no for block in pdf_blocks] == [1, 1, 2]
    assert [block.ordinal for block in pdf_blocks] == [1, 2, 3]
    assert [block.block_type for block in pdf_blocks] == [
        "heading",
        "text",
        "text",
    ]

    txt_blocks = _txt_document().to_persisted_blocks()
    assert [block.page_no for block in txt_blocks] == [None, None]


def test_page_to_persistence_kwargs_is_physical_only() -> None:
    physical = _pdf_document().pages[0].to_persistence_kwargs()
    assert physical["page_no"] == 1
    assert physical["char_start"] == 0
    assert physical["char_end"] == 10
    assert physical["parse_status"] == "succeeded"
    assert physical["rotation"] == 0
    assert physical["metadata"] == {"separator_after": True}
    with pytest.raises(ValueError, match="IR-only"):
        _txt_document().pages[0].to_persistence_kwargs()


# ---------------------------------------------------------------------------
# Fingerprint helpers
# ---------------------------------------------------------------------------


def test_parse_fingerprint_is_deterministic_structured_jcs() -> None:
    config_hash = parser_config_hash(_config())
    kwargs = {
        "source_sha256": SOURCE_SHA,
        "parser_id": "fixture",
        "parser_version": "1",
        "parser_config_hash": config_hash,
        "canonicalization_version": "1",
    }
    first = parse_fingerprint(**kwargs)
    second = parse_fingerprint(**kwargs)
    assert first == second
    assert len(first) == 64
    expected = fingerprint(
        {
            "source_sha256": SOURCE_SHA,
            "parser_id": "fixture",
            "parser_version": "1",
            "parser_config_hash": config_hash,
            "canonicalization_version": "1",
        }
    )
    assert first == expected


def test_parse_fingerprint_changes_with_version_config_and_canonicalization() -> None:
    config_hash = parser_config_hash(_config())
    base = {
        "source_sha256": SOURCE_SHA,
        "parser_id": "fixture",
        "parser_version": "1",
        "parser_config_hash": config_hash,
        "canonicalization_version": "1",
    }
    original = parse_fingerprint(**base)
    assert parse_fingerprint(**{**base, "parser_version": "2"}) != original
    assert (
        parse_fingerprint(**{**base, "canonicalization_version": "2"})
        != original
    )
    other_config_hash = parser_config_hash({"encoding": "utf-8", "kind": "x"})
    assert (
        parse_fingerprint(**{**base, "parser_config_hash": other_config_hash})
        != original
    )


def test_parser_config_hash_uses_canonical_json() -> None:
    assert parser_config_hash({"a": 1, "b": 2}) == parser_config_hash(
        {"b": 2, "a": 1}
    )
    assert len(parser_config_hash({"a": 1})) == 64
    assert parser_config_hash({"a": 1}) != parser_config_hash({"a": 1, "b": 2})
    # A0 accepts JSON-native arrays, not arbitrary Python tuples.
    with pytest.raises(ValueError, match="JSON-native"):
        parser_config_hash({"x": (1, 2)})


# ---------------------------------------------------------------------------
# Metadata / layout consistency
# ---------------------------------------------------------------------------


def test_document_metadata_hash_and_page_count_validation() -> None:
    with pytest.raises(ValueError, match="sha256"):
        DocumentMetadata(
            source_id="rsrc",
            original_filename="a.pdf",
            size_bytes=1,
            sha256="A" * 64,
            parser_id="fixture",
            parser_version="1",
            canonicalization_version="1",
            page_count=1,
            pagination_model="physical_pages",
            canonical_text_sha256="c" * 64,
            parser_config_hash="d" * 64,
            parse_fingerprint="e" * 64,
            text_layer_present=True,
        )
    with pytest.raises(ValueError, match="page_count must be null"):
        DocumentMetadata(
            source_id="rsrc",
            original_filename="a.txt",
            size_bytes=1,
            sha256=FILE_SHA,
            parser_id="txt",
            parser_version="1",
            canonicalization_version="1",
            page_count=1,
            pagination_model="none",
            canonical_text_sha256="c" * 64,
            parser_config_hash="d" * 64,
            parse_fingerprint="e" * 64,
            text_layer_present=True,
        )


def test_document_metadata_rejects_mismatched_parse_fingerprint() -> None:
    with pytest.raises(ValueError, match="parse_fingerprint"):
        dataclasses.replace(
            _txt_metadata("abc"), parse_fingerprint="e" * 64
        )


def test_canonical_text_sha256_mismatch_is_rejected() -> None:
    doc = _txt_document()
    bad_metadata = dataclasses.replace(
        doc.metadata, canonical_text_sha256="f" * 64
    )
    with pytest.raises(ValueError, match="canonical_text_sha256"):
        CanonicalDocument(
            ir_version=doc.ir_version,
            source_file_type=doc.source_file_type,
            mime_type=doc.mime_type,
            metadata=bad_metadata,
            canonical_text=doc.canonical_text,
            pages=doc.pages,
        )


def test_pdf_pagination_model_and_page_count_consistency() -> None:
    text = "abcdef"
    page = CanonicalPage(
        page_number=1,
        page_kind="physical",
        char_start=0,
        char_end=6,
        parse_status="succeeded",
    )
    with pytest.raises(ValueError, match="pagination_model"):
        CanonicalDocument(
            ir_version="1.0.0",
            source_file_type="pdf",
            mime_type="application/pdf",
            metadata=_metadata(text, page_count=None, pagination_model="none"),
            canonical_text=text,
            pages=[page],
        )
    with pytest.raises(ValueError, match="page_count"):
        CanonicalDocument(
            ir_version="1.0.0",
            source_file_type="pdf",
            mime_type="application/pdf",
            metadata=_pdf_metadata(text, 2),
            canonical_text=text,
            pages=[page],
        )


def test_mixing_physical_and_document_pages_is_rejected() -> None:
    text = "abcdef"
    physical = CanonicalPage(
        page_number=1,
        page_kind="physical",
        char_start=0,
        char_end=3,
        parse_status="succeeded",
    )
    document = CanonicalPage(
        page_number=None,
        page_kind="document",
        char_start=0,
        char_end=6,
        parse_status="succeeded",
    )
    with pytest.raises(ValueError, match="mix"):
        CanonicalDocument(
            ir_version="1.0.0",
            source_file_type="pdf",
            mime_type="application/pdf",
            metadata=_pdf_metadata(text, 2),
            canonical_text=text,
            pages=[physical, document],
        )


def test_ir_version_and_source_file_type_are_validated() -> None:
    doc = _txt_document()
    with pytest.raises(ValueError, match="ir_version"):
        dataclasses.replace(doc, ir_version="2.0.0")
    with pytest.raises(ValueError, match="source_file_type"):
        dataclasses.replace(doc, source_file_type="docx")


def test_parser_error_code_is_validated() -> None:
    error = ParserError("PDF_ENCRYPTED", "encrypted", recoverable=False, page_no=1)
    assert error.code == "PDF_ENCRYPTED"
    assert error.page_no == 1
    with pytest.raises(ValueError, match="unsupported parser error code"):
        ParserError("NOT_A_CODE", "bad")
