"""Parser contract and IR tests; no real parser is implemented in B1."""

from __future__ import annotations

import dataclasses
import json
import sys
from pathlib import Path

import pytest

from app.modules.rag.parser_contracts import (
    DocumentMetadata,
    ParsedBlock,
    ParsedDocument,
    ParsedPage,
    ParseWarning,
    Parser,
    ParserError,
    SourceInput,
)


def _metadata() -> DocumentMetadata:
    return DocumentMetadata(
        title=None,
        author=None,
        creator=None,
        producer=None,
        page_count=1,
        source_sha256="a" * 64,
        parser_id="fixture",
        parser_version="1",
        text_layer_present=True,
        canonical_text_sha256="b" * 64,
    )


def test_parser_contract_has_no_pymupdf_leak() -> None:
    assert "pymupdf" not in sys.modules
    with pytest.raises(TypeError):
        Parser()  # type: ignore[abstract]
    assert issubclass(Parser, object)
    assert dataclasses.is_dataclass(SourceInput)
    assert dataclasses.is_dataclass(ParsedDocument)
    assert "block_id" not in {field.name for field in dataclasses.fields(ParsedBlock)}


def test_parsed_document_accepts_exact_offsets() -> None:
    text = "第一章\n内容"
    doc = ParsedDocument(
        metadata=_metadata(),
        canonical_text=text,
        pages=[
            ParsedPage(
                page_no=1,
                printed_page_label="i",
                char_start=0,
                char_end=len(text),
            )
        ],
        blocks=[
            ParsedBlock(
                ordinal=1,
                block_type="heading",
                text="第一章",
                page_no=1,
                char_start=0,
                char_end=3,
                heading_path=[],
                bbox=None,
                metadata={},
            ),
            ParsedBlock(
                ordinal=2,
                block_type="text",
                text="内容",
                page_no=1,
                char_start=4,
                char_end=6,
                heading_path=["第一章"],
            ),
        ],
        warnings=[ParseWarning(code="PAGE_WITHOUT_TEXT", message="none")],
    )
    assert doc.blocks[0].text == text[0:3]
    assert doc.blocks[1].text == text[4:6]
    assert doc.pages[0].printed_page_label == "i"
    # The IR is ordinary JSON-compatible structured data for future artifacts.
    json.dumps(dataclasses.asdict(doc), ensure_ascii=False)


def test_parsed_document_rejects_text_offset_mismatch() -> None:
    with pytest.raises(ValueError, match="does not match"):
        ParsedDocument(
            metadata=_metadata(),
            canonical_text="abc",
            pages=[],
            blocks=[
                ParsedBlock(
                    ordinal=1,
                    block_type="text",
                    text="abd",
                    page_no=None,
                    char_start=0,
                    char_end=3,
                )
            ],
        )


def test_parsed_block_unknown_type_and_invalid_range() -> None:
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


def test_parser_error_code_is_validated() -> None:
    error = ParserError("PDF_ENCRYPTED", "encrypted", recoverable=False, page_no=1)
    assert error.code == "PDF_ENCRYPTED"
    assert error.page_no == 1
    with pytest.raises(ValueError, match="unsupported parser error code"):
        ParserError("NOT_A_CODE", "bad")


def test_source_input_uses_path_not_parser_types(tmp_path: Path) -> None:
    source = SourceInput(
        path=tmp_path / "book.txt",
        source_sha256="c" * 64,
        media_type="text/plain",
        original_filename="book.txt",
        parser_config={"encoding": "utf-8"},
    )
    assert source.path.name == "book.txt"
    assert source.parser_config["encoding"] == "utf-8"
