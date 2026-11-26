"""Parser Protocol and minimal ParsedDocument IR for M1-B.

This module defines contracts only.  It does not import PyMuPDF or implement
any PDF/TXT parser.  Offsets are Document-global Python Unicode code point
offsets, expressed as half-open ``[start, end)`` ranges.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Mapping, Protocol

BlockType = Literal[
    "text",
    "heading",
    "code",
    "table",
    "figure",
    "list",
    "unknown",
]

BLOCK_TYPES: frozenset[str] = frozenset(
    {"text", "heading", "code", "table", "figure", "list", "unknown"}
)

PARSER_ERROR_CODES: frozenset[str] = frozenset(
    {
        "PARSER_UNSUPPORTED",
        "PDF_ENCRYPTED",
        "PDF_NO_TEXT_LAYER",
        "PDF_CORRUPT",
        "PDF_PAGE_LIMIT_EXCEEDED",
        "PARSER_TIMEOUT",
        "TEXT_ENCODING_ERROR",
        "TEXT_EMPTY",
    }
)


@dataclass(frozen=True)
class SourceInput:
    """Input passed to a Parser adapter."""

    path: Path
    source_sha256: str
    media_type: str
    original_filename: str
    parser_config: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ParseWarning:
    code: str
    message: str
    page_no: int | None = None


@dataclass(frozen=True)
class DocumentMetadata:
    title: str | None
    author: str | None
    creator: str | None
    producer: str | None
    page_count: int
    source_sha256: str
    parser_id: str
    parser_version: str
    text_layer_present: bool
    canonical_text_sha256: str


@dataclass(frozen=True)
class ParsedPage:
    page_no: int
    printed_page_label: str | None
    char_start: int
    char_end: int

    def __post_init__(self) -> None:
        if self.page_no < 1:
            raise ValueError("page_no must be >= 1")
        if self.char_start < 0:
            raise ValueError("page char_start must be >= 0")
        if self.char_end < self.char_start:
            raise ValueError("page char_end must be >= char_start")


@dataclass(frozen=True)
class ParsedBlock:
    ordinal: int
    block_type: BlockType
    text: str
    page_no: int | None
    char_start: int
    char_end: int
    heading_path: list[str] = field(default_factory=list)
    bbox: tuple[float, float, float, float] | None = None
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.ordinal < 1:
            raise ValueError("block ordinal must be >= 1")
        if self.block_type not in BLOCK_TYPES:
            raise ValueError(f"unsupported block_type: {self.block_type}")
        if self.page_no is not None and self.page_no < 1:
            raise ValueError("page_no must be >= 1 when present")
        if self.char_start < 0:
            raise ValueError("block char_start must be >= 0")
        if self.char_end < self.char_start:
            raise ValueError("block char_end must be >= char_start")
        if self.bbox is not None and len(self.bbox) != 4:
            raise ValueError("bbox must contain four coordinates")


@dataclass(frozen=True)
class ParsedDocument:
    metadata: DocumentMetadata
    canonical_text: str
    pages: list[ParsedPage]
    blocks: list[ParsedBlock]
    warnings: list[ParseWarning] = field(default_factory=list)

    def __post_init__(self) -> None:
        text_length = len(self.canonical_text)
        previous_ordinal = 0
        for page in self.pages:
            if page.char_end > text_length:
                raise ValueError("page char_end exceeds canonical text")
        for block in self.blocks:
            if block.ordinal <= previous_ordinal:
                raise ValueError("block ordinals must be strictly increasing")
            previous_ordinal = block.ordinal
            if block.char_end > text_length:
                raise ValueError("block char_end exceeds canonical text")
            actual = self.canonical_text[block.char_start : block.char_end]
            if actual != block.text:
                raise ValueError(
                    "block text does not match canonical text at its offsets"
                )


class ParserError(Exception):
    """A parser failure with a stable machine-readable code."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        recoverable: bool = False,
        page_no: int | None = None,
    ) -> None:
        if code not in PARSER_ERROR_CODES:
            raise ValueError(f"unsupported parser error code: {code}")
        super().__init__(message)
        self.code = code
        self.message = message
        self.recoverable = recoverable
        self.page_no = page_no


class Parser(Protocol):
    """Parser adapter contract; no implementation lives in M03 B1."""

    parser_id: str
    parser_version: str
    supported_media_types: frozenset[str]

    def parse(self, source: SourceInput) -> ParsedDocument:
        """Parse one source file into the minimal M03 IR."""
        ...
