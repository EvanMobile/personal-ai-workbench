"""Canonical Parser IR and Parser Protocol (A0 Contract v1.0.1).

This module is the B3-A4 alignment of the M03 Parser contract with the frozen
A0 Contract v1.0.1 (``reports/PAW-B3A-A0-CONTRACT-20261202.md``).  It defines
pure data structures and validation only: it imports no parser library and no
storage/A3 module.

Two distinct shapes live here:

* :class:`CanonicalDocument` / :class:`CanonicalPage` / :class:`CanonicalBlock`
  are the canonical nested IR.  This is the parse output a future Parser
  Adapter must return.
* :class:`ParsedBlock` is the *persistence projection* consumed by
  ``DocumentBlockService.bulk_create``.  Its constructor is frozen for A1/A2
  compatibility and is not the canonical IR.

Character ranges are Unicode **code points**, half-open ``[start, end)``,
matching Python ``str`` slicing.  They are never UTF-8 byte or UTF-16 code
unit offsets.  The canonical text is the single source of truth; every Page
and Block range indexes into it.
"""

from __future__ import annotations

import hashlib
import math
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Literal, Mapping, Protocol, Sequence

from app.core.canonical_json import fingerprint
from app.modules.rag.parser_warnings import (
    WARNING_CODES,
    WARNING_SEVERITIES,
    default_severity,
)

IR_VERSION = "1.0.0"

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

SOURCE_FILE_TYPES: frozenset[str] = frozenset({"pdf", "txt", "md"})

PAGE_KINDS: frozenset[str] = frozenset({"physical", "document"})

PAGINATION_MODELS: frozenset[str] = frozenset({"physical_pages", "none"})

PAGE_PARSE_STATUSES: frozenset[str] = frozenset(
    {"succeeded", "empty", "no_text_layer", "failed"}
)

PAGE_ROTATIONS: frozenset[int] = frozenset({0, 90, 180, 270})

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

_HASH_RE = re.compile(r"[0-9a-f]{64}\Z")
_PHYSICAL_SEPARATOR = "\n"


# ---------------------------------------------------------------------------
# Small validation helpers
# ---------------------------------------------------------------------------


def _require_non_empty_str(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError(f"{name} must be a non-empty string")
    return value


def _require_int(value: Any, name: str, *, minimum: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an int")
    if minimum is not None and value < minimum:
        raise ValueError(f"{name} must be >= {minimum}")
    return value


def _require_sha256_hex(value: Any, name: str) -> str:
    if not isinstance(value, str) or _HASH_RE.fullmatch(value) is None:
        raise ValueError(f"{name} must be 64 lowercase hexadecimal characters")
    return value


def _is_finite_number(value: Any) -> bool:
    return (
        not isinstance(value, bool)
        and isinstance(value, (int, float))
        and math.isfinite(value)
    )


def _require_optional_non_negative_number(value: Any, name: str) -> None:
    if value is None:
        return
    if not _is_finite_number(value) or value < 0:
        raise ValueError(f"{name} must be null or a finite non-negative number")


def _json_native(value: Any, path: str) -> Any:
    """Validate and copy a value into the JSON data model.

    Only JSON-native values are accepted (``null``/bool/string/finite
    number/list/object).  Python tuples and arbitrary objects (parser handles,
    ``Path``, ``datetime``, ...) are rejected rather than normalized, matching
    A0 Contract v1.0.1 section 5.1.1.
    """

    if value is None or isinstance(value, (bool, str)):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"{path} must not contain NaN or Infinity")
        return value
    if isinstance(value, list):
        return [_json_native(item, f"{path}[{index}]") for index, item in enumerate(value)]
    if isinstance(value, Mapping):
        result: dict[str, Any] = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise ValueError(f"{path} keys must be strings")
            result[key] = _json_native(item, f"{path}.{key}")
        return result
    raise ValueError(
        f"{path} must contain only JSON-native values, got "
        f"{type(value).__name__}"
    )


def _json_mapping(value: Any, path: str) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise ValueError(f"{path} must be a mapping")
    normalized = _json_native(value, path)
    assert isinstance(normalized, dict)  # narrowed by _json_native
    return normalized


def _string_list(value: Any, path: str) -> list[str]:
    if not isinstance(value, (list, tuple)):
        raise ValueError(f"{path} must be a list of strings")
    result: list[str] = []
    for index, item in enumerate(value):
        if not isinstance(item, str):
            raise ValueError(f"{path}[{index}] must be a string")
        result.append(item)
    return result


# ---------------------------------------------------------------------------
# Public fingerprint helpers
# ---------------------------------------------------------------------------


def canonical_text_sha256(text: str) -> str:
    """Return ``SHA256(UTF8(canonical_text))`` as lowercase hex.

    This is deliberately distinct from ``len(text)``: the hash is over UTF-8
    bytes, while character ranges count Unicode code points.
    """

    if not isinstance(text, str):
        raise ValueError("canonical text must be a str")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def parser_config_hash(config: Mapping[str, Any]) -> str:
    """Return the JCS SHA-256 of the effective Parser Config.

    Callers must supply the full effective config, including defaults, so an
    omitted parameter and an explicit default normalize identically.
    """

    if not isinstance(config, Mapping):
        raise ValueError("parser_config must be a mapping")
    return fingerprint(_json_mapping(config, "parser_config"))


def parse_fingerprint(
    *,
    source_sha256: str,
    parser_id: str,
    parser_version: str,
    parser_config_hash: str,
    canonicalization_version: str,
) -> str:
    """Return the A0 section 5.1.1 structured parse fingerprint.

    The payload is a JSON object with exactly these five fields; it is never
    built by string concatenation and never contains random or transient data.
    """

    _require_sha256_hex(source_sha256, "source_sha256")
    _require_sha256_hex(parser_config_hash, "parser_config_hash")
    _require_non_empty_str(parser_id, "parser_id")
    _require_non_empty_str(parser_version, "parser_version")
    _require_non_empty_str(canonicalization_version, "canonicalization_version")
    payload = {
        "source_sha256": source_sha256,
        "parser_id": parser_id,
        "parser_version": parser_version,
        "parser_config_hash": parser_config_hash,
        "canonicalization_version": canonicalization_version,
    }
    return fingerprint(payload)


# ---------------------------------------------------------------------------
# Canonical IR
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ParseWarning:
    """One structured warning attached to a Document or Page."""

    code: str
    message: str
    severity: str = "warning"
    page_number: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.code, str) or self.code not in WARNING_CODES:
            raise ValueError(f"unregistered warning code: {self.code!r}")
        _require_non_empty_str(self.message, "warning message")
        if (
            not isinstance(self.severity, str)
            or self.severity not in WARNING_SEVERITIES
        ):
            raise ValueError(
                f"warning severity must be one of {sorted(WARNING_SEVERITIES)}, "
                f"got {self.severity!r}"
            )
        if self.page_number is not None:
            _require_int(self.page_number, "warning page_number", minimum=1)

    @classmethod
    def for_code(
        cls,
        code: str,
        message: str,
        *,
        page_number: int | None = None,
    ) -> "ParseWarning":
        """Build a warning using the registry's natural severity."""

        if code not in WARNING_CODES:
            raise ValueError(f"unregistered warning code: {code!r}")
        return cls(
            code=code,
            message=message,
            severity=default_severity(code),
            page_number=page_number,
        )


@dataclass(frozen=True)
class DocumentMetadata:
    """A0 section 5.1 Document metadata (required + nullable optional)."""

    source_id: str
    original_filename: str
    size_bytes: int
    sha256: str
    parser_id: str
    parser_version: str
    canonicalization_version: str
    page_count: int | None
    pagination_model: str
    canonical_text_sha256: str
    parser_config_hash: str
    parse_fingerprint: str
    text_layer_present: bool
    title: str | None = None
    author: str | None = None
    creator: str | None = None
    producer: str | None = None
    language: str | None = None

    def __post_init__(self) -> None:
        _require_non_empty_str(self.source_id, "source_id")
        _require_non_empty_str(self.original_filename, "original_filename")
        _require_int(self.size_bytes, "size_bytes", minimum=0)
        _require_sha256_hex(self.sha256, "sha256")
        _require_non_empty_str(self.parser_id, "parser_id")
        _require_non_empty_str(self.parser_version, "parser_version")
        _require_non_empty_str(
            self.canonicalization_version, "canonicalization_version"
        )
        _require_sha256_hex(
            self.canonical_text_sha256, "canonical_text_sha256"
        )
        _require_sha256_hex(self.parser_config_hash, "parser_config_hash")
        _require_sha256_hex(self.parse_fingerprint, "parse_fingerprint")
        if not isinstance(self.text_layer_present, bool):
            raise ValueError("text_layer_present must be a bool")
        if (
            not isinstance(self.pagination_model, str)
            or self.pagination_model not in PAGINATION_MODELS
        ):
            raise ValueError(
                f"pagination_model must be one of {sorted(PAGINATION_MODELS)}"
            )
        if self.pagination_model == "physical_pages":
            _require_int(self.page_count, "page_count", minimum=1)
        elif self.page_count is not None:
            raise ValueError(
                "page_count must be null when pagination_model is 'none'"
            )
        for name in (
            "title",
            "author",
            "creator",
            "producer",
            "language",
        ):
            value = getattr(self, name)
            if value is not None and not isinstance(value, str):
                raise ValueError(f"{name} must be a string or null")

        expected_fingerprint = parse_fingerprint(
            source_sha256=self.sha256,
            parser_id=self.parser_id,
            parser_version=self.parser_version,
            parser_config_hash=self.parser_config_hash,
            canonicalization_version=self.canonicalization_version,
        )
        if self.parse_fingerprint != expected_fingerprint:
            raise ValueError(
                "parse_fingerprint does not match the A0 structured payload"
            )


@dataclass(frozen=True)
class CanonicalBlock:
    """A0 section 2.3 Block; ``type`` is the canonical field name."""

    ordinal: int
    type: str
    content: str
    char_start: int
    char_end: int
    heading_path: list[str] = field(default_factory=list)
    bbox: tuple[float, float, float, float] | None = None
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _require_int(self.ordinal, "block ordinal", minimum=1)
        if not isinstance(self.type, str) or self.type not in BLOCK_TYPES:
            raise ValueError(f"unsupported block type: {self.type!r}")
        _require_non_empty_str(self.content, "block content")
        _require_int(self.char_start, "block char_start", minimum=0)
        _require_int(self.char_end, "block char_end", minimum=0)
        if self.char_end < self.char_start:
            raise ValueError("block char_end must be >= char_start")
        if len(self.content) != self.char_end - self.char_start:
            raise ValueError(
                "block content length must equal char_end - char_start"
            )
        object.__setattr__(
            self, "heading_path", _string_list(self.heading_path, "heading_path")
        )
        if self.bbox is not None:
            if not isinstance(self.bbox, (list, tuple)) or len(self.bbox) != 4:
                raise ValueError("bbox must contain exactly four coordinates")
            if not all(_is_finite_number(item) for item in self.bbox):
                raise ValueError(
                    "bbox coordinates must be finite numbers"
                )
            object.__setattr__(self, "bbox", tuple(self.bbox))
        object.__setattr__(
            self, "metadata", _json_mapping(self.metadata, "block metadata")
        )


@dataclass(frozen=True)
class CanonicalPage:
    """A0 section 2.2 Page; physical for PDF, document for TXT/MD."""

    page_number: int | None
    page_kind: str
    char_start: int
    char_end: int
    parse_status: str
    printed_page_label: str | None = None
    width_pt: float | None = None
    height_pt: float | None = None
    rotation: int = 0
    warnings: list[ParseWarning] = field(default_factory=list)
    metadata: Mapping[str, Any] = field(default_factory=dict)
    blocks: list[CanonicalBlock] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not isinstance(self.page_kind, str) or self.page_kind not in PAGE_KINDS:
            raise ValueError(f"page_kind must be one of {sorted(PAGE_KINDS)}")
        if self.page_kind == "physical":
            _require_int(self.page_number, "physical page_number", minimum=1)
        elif self.page_number is not None:
            raise ValueError("document page page_number must be null")

        _require_int(self.char_start, "page char_start", minimum=0)
        _require_int(self.char_end, "page char_end", minimum=0)
        if self.char_end < self.char_start:
            raise ValueError("page char_end must be >= char_start")

        if (
            not isinstance(self.parse_status, str)
            or self.parse_status not in PAGE_PARSE_STATUSES
        ):
            raise ValueError(
                f"parse_status must be one of {sorted(PAGE_PARSE_STATUSES)}"
            )

        if self.printed_page_label is not None and not isinstance(
            self.printed_page_label, str
        ):
            raise ValueError("printed_page_label must be a string or null")
        _require_optional_non_negative_number(self.width_pt, "width_pt")
        _require_optional_non_negative_number(self.height_pt, "height_pt")
        if (
            isinstance(self.rotation, bool)
            or not isinstance(self.rotation, int)
            or self.rotation not in PAGE_ROTATIONS
        ):
            raise ValueError(
                f"rotation must be one of {sorted(PAGE_ROTATIONS)}"
            )

        if not isinstance(self.warnings, (list, tuple)):
            raise ValueError("page warnings must be a list")
        for index, warning in enumerate(self.warnings):
            if not isinstance(warning, ParseWarning):
                raise ValueError(f"warnings[{index}] must be a ParseWarning")
        object.__setattr__(self, "warnings", list(self.warnings))

        if not isinstance(self.blocks, (list, tuple)):
            raise ValueError("page blocks must be a list")
        for index, block in enumerate(self.blocks):
            if not isinstance(block, CanonicalBlock):
                raise ValueError(f"blocks[{index}] must be a CanonicalBlock")
        object.__setattr__(self, "blocks", list(self.blocks))

        object.__setattr__(
            self, "metadata", _json_mapping(self.metadata, "page metadata")
        )

        if self.parse_status != "succeeded":
            if self.char_start != self.char_end:
                raise ValueError(
                    f"page with parse_status={self.parse_status!r} must have a "
                    "zero-length char range"
                )
            if self.blocks:
                raise ValueError(
                    f"page with parse_status={self.parse_status!r} must not "
                    "contain blocks"
                )

        if self.page_kind == "document":
            if self.rotation != 0:
                raise ValueError("document page rotation must be 0")
            if (
                self.printed_page_label is not None
                or self.width_pt is not None
                or self.height_pt is not None
            ):
                raise ValueError(
                    "document page must not carry physical page dimensions or "
                    "a printed page label"
                )
            for block in self.blocks:
                if block.bbox is not None:
                    raise ValueError(
                        "document page blocks must not carry a physical bbox"
                    )

    def to_persistence_kwargs(self) -> dict[str, Any]:
        """Return kwargs for a physical Page row.

        Logical document pages are IR-only and must never become
        ``rag_document_pages`` rows, so calling this on one is a programmer
        error.  The returned dict mirrors ``PageCreate`` without importing it.
        """

        if self.page_kind != "physical":
            raise ValueError(
                "document pages are IR-only and cannot be persisted as "
                "rag_document_pages rows"
            )
        return {
            "page_no": self.page_number,
            "char_start": self.char_start,
            "char_end": self.char_end,
            "parse_status": self.parse_status,
            "printed_page_label": self.printed_page_label,
            "width_pt": self.width_pt,
            "height_pt": self.height_pt,
            "rotation": self.rotation,
            "warnings": [asdict(warning) for warning in self.warnings],
            "metadata": dict(self.metadata),
        }


@dataclass(frozen=True)
class CanonicalDocument:
    """A0 section 2.1 nested Canonical Document IR."""

    ir_version: str
    source_file_type: str
    mime_type: str
    metadata: DocumentMetadata
    canonical_text: str
    pages: list[CanonicalPage]
    warnings: list[ParseWarning] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.ir_version != IR_VERSION:
            raise ValueError(
                f"ir_version must be {IR_VERSION!r}, got {self.ir_version!r}"
            )
        if (
            not isinstance(self.source_file_type, str)
            or self.source_file_type not in SOURCE_FILE_TYPES
        ):
            raise ValueError(
                f"source_file_type must be one of {sorted(SOURCE_FILE_TYPES)}"
            )
        _require_non_empty_str(self.mime_type, "mime_type")
        if not isinstance(self.metadata, DocumentMetadata):
            raise ValueError("metadata must be a DocumentMetadata")
        if not isinstance(self.canonical_text, str):
            raise ValueError("canonical_text must be a str")

        if not isinstance(self.pages, (list, tuple)) or not self.pages:
            raise ValueError("document must contain at least one page")
        for index, page in enumerate(self.pages):
            if not isinstance(page, CanonicalPage):
                raise ValueError(f"pages[{index}] must be a CanonicalPage")
        object.__setattr__(self, "pages", list(self.pages))

        if not isinstance(self.warnings, (list, tuple)):
            raise ValueError("document warnings must be a list")
        for index, warning in enumerate(self.warnings):
            if not isinstance(warning, ParseWarning):
                raise ValueError(f"warnings[{index}] must be a ParseWarning")
        object.__setattr__(self, "warnings", list(self.warnings))

        text_length = len(self.canonical_text)
        if canonical_text_sha256(self.canonical_text) != (
            self.metadata.canonical_text_sha256
        ):
            raise ValueError(
                "canonical_text_sha256 does not match SHA256(UTF8(canonical_text))"
            )

        page_kinds = {page.page_kind for page in self.pages}
        if len(page_kinds) != 1:
            raise ValueError(
                "a document must not mix physical and document pages"
            )

        if self.source_file_type == "pdf":
            self._validate_physical_layout(text_length)
        else:
            self._validate_document_layout(text_length)

        self._validate_blocks(text_length)

    def _validate_physical_layout(self, text_length: int) -> None:
        if self.metadata.pagination_model != "physical_pages":
            raise ValueError(
                "pdf documents must use pagination_model='physical_pages'"
            )
        if self.metadata.page_count != len(self.pages):
            raise ValueError(
                "metadata.page_count must equal the number of physical pages"
            )
        if any(page.page_kind != "physical" for page in self.pages):
            raise ValueError("pdf documents may contain only physical pages")

        expected_numbers = list(range(1, len(self.pages) + 1))
        actual_numbers = [page.page_number for page in self.pages]
        if actual_numbers != expected_numbers:
            raise ValueError(
                "physical page_number values must be continuous 1..N"
            )

        previous: CanonicalPage | None = None
        for page in self.pages:
            if page.char_start > text_length or page.char_end > text_length:
                raise ValueError("page char range exceeds canonical text")
            if previous is None:
                if page.char_start != 0:
                    raise ValueError("first physical page char_start must be 0")
            else:
                if page.char_start != previous.char_end + 1:
                    raise ValueError(
                        "adjacent physical pages must be separated by exactly "
                        "one character"
                    )
                gap = self.canonical_text[
                    previous.char_end : page.char_start
                ]
                if gap != _PHYSICAL_SEPARATOR:
                    raise ValueError(
                        "physical page separator must be exactly one '\\n'"
                    )
            previous = page

        if self.pages[-1].char_end != text_length:
            raise ValueError(
                "last physical page char_end must equal len(canonical_text)"
            )

    def _validate_document_layout(self, text_length: int) -> None:
        if self.metadata.pagination_model != "none":
            raise ValueError(
                "txt/md documents must use pagination_model='none'"
            )
        if self.metadata.page_count is not None:
            raise ValueError("txt/md metadata.page_count must be null")
        if len(self.pages) != 1:
            raise ValueError(
                "txt/md documents must contain exactly one logical page"
            )
        page = self.pages[0]
        if page.page_kind != "document":
            raise ValueError("txt/md page_kind must be 'document'")
        if page.page_number is not None:
            raise ValueError("txt/md logical page page_number must be null")
        if page.char_start != 0:
            raise ValueError("logical page char_start must be 0")
        if page.char_end != text_length:
            raise ValueError(
                "logical page char_end must equal len(canonical_text)"
            )

    def _validate_blocks(self, text_length: int) -> None:
        expected_ordinal = 1
        previous_char_start = -1
        for page in self.pages:
            for block in page.blocks:
                if block.ordinal != expected_ordinal:
                    raise ValueError(
                        "block ordinals must be document-global continuous "
                        f"1..N; expected {expected_ordinal}, got {block.ordinal}"
                    )
                expected_ordinal += 1
                if block.char_start < previous_char_start:
                    raise ValueError(
                        "block ordinal order must follow canonical text order"
                    )
                previous_char_start = block.char_start
                if (
                    block.char_start < page.char_start
                    or block.char_end > page.char_end
                ):
                    raise ValueError(
                        f"block ordinal {block.ordinal} is outside its parent "
                        "page char range"
                    )
                if block.char_end > text_length:
                    raise ValueError("block char range exceeds canonical text")
                if (
                    self.canonical_text[block.char_start : block.char_end]
                    != block.content
                ):
                    raise ValueError(
                        f"block ordinal {block.ordinal} content does not match "
                        "canonical_text at its char range"
                    )

    def to_persisted_blocks(self) -> tuple["ParsedBlock", ...]:
        """Project the nested IR onto the frozen persistence ``ParsedBlock``.

        Physical pages supply ``page_no`` from ``page_number``; logical
        document pages yield ``page_no=None``.  Ordinals are already
        document-global, so they are carried over unchanged.
        """

        projected: list[ParsedBlock] = []
        for page in self.pages:
            page_no = page.page_number if page.page_kind == "physical" else None
            for block in page.blocks:
                projected.append(
                    ParsedBlock(
                        ordinal=block.ordinal,
                        block_type=block.type,  # type: ignore[arg-type]
                        text=block.content,
                        page_no=page_no,
                        char_start=block.char_start,
                        char_end=block.char_end,
                        heading_path=list(block.heading_path),
                        bbox=block.bbox,
                        metadata=dict(block.metadata),
                    )
                )
        return tuple(projected)


# ---------------------------------------------------------------------------
# Persistence projection (frozen constructor; consumed by blocks.py and A1/A2)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ParsedBlock:
    """Persistence projection of one CanonicalBlock (not the canonical IR).

    The constructor deliberately keeps the pre-A4 field names so
    ``DocumentBlockService.bulk_create`` and existing A1/A2 tests keep working
    unchanged.  Canonical output should be produced as
    :class:`CanonicalDocument` and projected with
    :meth:`CanonicalDocument.to_persisted_blocks`.
    """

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


# ---------------------------------------------------------------------------
# Parser input and protocol
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SourceInput:
    """Verified parser input, structurally compatible with the A3 snapshot.

    ``from_snapshot`` reads attributes only, so this module never imports A3.
    """

    source_id: str
    content: bytes
    source_sha256: str
    size_bytes: int
    media_type: str
    original_filename: str
    parser_config: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _require_non_empty_str(self.source_id, "source_id")
        if not isinstance(self.content, bytes):
            raise ValueError("content must be bytes")
        _require_sha256_hex(self.source_sha256, "source_sha256")
        _require_int(self.size_bytes, "size_bytes", minimum=0)
        if self.size_bytes != len(self.content):
            raise ValueError("size_bytes must equal len(content)")
        _require_non_empty_str(self.media_type, "media_type")
        _require_non_empty_str(self.original_filename, "original_filename")
        object.__setattr__(
            self, "parser_config", _json_mapping(self.parser_config, "parser_config")
        )

    @classmethod
    def from_snapshot(
        cls,
        snapshot: Any,
        parser_config: Mapping[str, Any] | None = None,
    ) -> "SourceInput":
        """Build input from A3 ``VerifiedSourceSnapshot`` attributes.

        The completed A3 snapshot exposes ``source_id`` / ``content`` /
        ``size_bytes`` / ``media_type`` / ``original_filename`` plus
        ``sha256``.  A0 names that hash ``source_sha256``, so the A3
        ``sha256`` value populates this field.  ``source_sha256`` is also
        accepted for forward compatibility.  A3 is never imported.
        """

        source_sha256 = getattr(snapshot, "sha256", None)
        if source_sha256 is None:
            source_sha256 = getattr(snapshot, "source_sha256", None)
        config = parser_config
        if config is None:
            config = getattr(snapshot, "parser_config", {})
        if config is None:
            config = {}
        return cls(
            source_id=getattr(snapshot, "source_id"),
            content=getattr(snapshot, "content"),
            source_sha256=source_sha256,
            size_bytes=getattr(snapshot, "size_bytes"),
            media_type=getattr(snapshot, "media_type"),
            original_filename=getattr(snapshot, "original_filename"),
            parser_config=config,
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
    """Parser adapter contract; no parser implementation lives in M03."""

    parser_id: str
    parser_version: str
    supported_media_types: frozenset[str]

    def parse(self, source: SourceInput) -> CanonicalDocument:
        """Parse one verified source into the canonical nested IR."""
        ...


__all__ = [
    "BLOCK_TYPES",
    "CanonicalBlock",
    "CanonicalDocument",
    "CanonicalPage",
    "DocumentMetadata",
    "IR_VERSION",
    "PAGE_KINDS",
    "PAGE_PARSE_STATUSES",
    "PAGE_ROTATIONS",
    "PAGINATION_MODELS",
    "PARSER_ERROR_CODES",
    "ParseWarning",
    "ParsedBlock",
    "Parser",
    "ParserError",
    "SOURCE_FILE_TYPES",
    "SourceInput",
    "canonical_text_sha256",
    "parse_fingerprint",
    "parser_config_hash",
]
