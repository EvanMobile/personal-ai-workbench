"""B3-C TXT Parser Adapter.

The adapter consumes a verified ``SourceInput``, runs the B3-B preflight once,
and builds an A0 v1.0.1 ``CanonicalDocument``.  It never reads the source file,
opens a database session, or writes ORM rows.

TXT uses exactly one logical ``document`` Page.  It never creates a physical
Page row.  Blocks are blank-line-separated paragraphs with Document-global
Unicode code point, half-open character ranges.
"""

from __future__ import annotations

from typing import Any

from app.modules.rag.parser_contracts import (
    IR_VERSION,
    CanonicalBlock,
    CanonicalDocument,
    CanonicalPage,
    DocumentMetadata,
    ParserError,
    SourceInput,
    canonical_text_sha256,
    parse_fingerprint,
    parser_config_hash,
)
from app.modules.rag.preflight import (
    PreflightResult,
    TXT_MEDIA_TYPE,
    resolve_txt_parser_config,
    run_txt_preflight,
)

TXT_PARSER_ID = "txt"
TXT_PARSER_VERSION = "1"
TXT_CANONICALIZATION_VERSION = "txt-utf8-bomstrip-lf-v1"
TXT_BLOCK_STRATEGY = "blank-line-paragraphs-v1"


def _paragraph_spans(text: str) -> list[tuple[int, int]]:
    """Return non-blank paragraph spans, preserving original text offsets.

    A paragraph is one or more consecutive non-blank lines.  Blank lines
    (including whitespace-only lines) separate paragraphs.  Leading/trailing
    blank lines and the newline at the end of a paragraph are not claimed by a
    Block; gaps are allowed by the A0 contract.
    """

    spans: list[tuple[int, int]] = []
    line_start = 0
    block_start: int | None = None
    block_end: int | None = None

    while True:
        newline = text.find("\n", line_start)
        line_end = len(text) if newline == -1 else newline
        line = text[line_start:line_end]
        if line.strip():
            if block_start is None:
                block_start = line_start
            block_end = line_end
        elif block_start is not None:
            spans.append((block_start, block_end))
            block_start = None
            block_end = None

        if newline == -1:
            break
        line_start = newline + 1

    if block_start is not None:
        spans.append((block_start, block_end))
    return spans


def _build_blocks(text: str) -> list[CanonicalBlock]:
    blocks: list[CanonicalBlock] = []
    for ordinal, (char_start, char_end) in enumerate(
        _paragraph_spans(text), start=1
    ):
        content = text[char_start:char_end]
        if not content.strip():
            # Defensive: _paragraph_spans only returns non-blank lines.
            continue
        blocks.append(
            CanonicalBlock(
                ordinal=ordinal,
                type="text",
                content=content,
                char_start=char_start,
                char_end=char_end,
                heading_path=[],
                bbox=None,
                metadata={},
            )
        )
    return blocks


class TxtParser:
    """First real Parser Adapter: strict UTF-8 TXT to Canonical IR."""

    parser_id = TXT_PARSER_ID
    parser_version = TXT_PARSER_VERSION
    supported_media_types = frozenset({TXT_MEDIA_TYPE})

    def parse(self, source: SourceInput) -> CanonicalDocument:
        """Run preflight and build the Canonical Document in one call."""

        return self.parse_preflight(source, run_txt_preflight(source))

    def parse_preflight(
        self, source: SourceInput, preflight: PreflightResult
    ) -> CanonicalDocument:
        """Build the Canonical Document from an existing preflight result.

        This is the B3-E integration point: a ParsingFacade can run preflight
        once for the Quality Gate, then pass the same result to the parser
        without decoding or reading the source again.
        """

        expected_config, config_error = resolve_txt_parser_config(
            source.parser_config
        )
        if config_error is not None:
            raise ParserError("PARSER_UNSUPPORTED", config_error)

        mismatches: list[str] = []
        for field in (
            "source_id",
            "source_sha256",
            "size_bytes",
            "media_type",
            "original_filename",
        ):
            if getattr(preflight, field) != getattr(source, field):
                mismatches.append(field)
        if dict(preflight.effective_parser_config) != expected_config:
            mismatches.append("effective_parser_config")
        if mismatches:
            raise ParserError(
                "PARSER_UNSUPPORTED",
                "preflight result does not match this SourceInput: "
                + ", ".join(mismatches),
            )

        if not preflight.allowed:
            assert preflight.error_code is not None
            assert preflight.error_message is not None
            raise ParserError(preflight.error_code, preflight.error_message)
        text = preflight.text
        if text is None:  # pragma: no cover - PreflightResult enforces this
            raise ParserError(
                "PARSER_UNSUPPORTED", "preflight result has no text"
            )

        config = dict(preflight.effective_parser_config)
        config_hash = parser_config_hash(config)
        fingerprint = parse_fingerprint(
            source_sha256=source.source_sha256,
            parser_id=self.parser_id,
            parser_version=self.parser_version,
            parser_config_hash=config_hash,
            canonicalization_version=TXT_CANONICALIZATION_VERSION,
        )
        metadata = DocumentMetadata(
            source_id=source.source_id,
            original_filename=source.original_filename,
            size_bytes=source.size_bytes,
            sha256=source.source_sha256,
            parser_id=self.parser_id,
            parser_version=self.parser_version,
            canonicalization_version=TXT_CANONICALIZATION_VERSION,
            page_count=None,
            pagination_model="none",
            canonical_text_sha256=canonical_text_sha256(text),
            parser_config_hash=config_hash,
            parse_fingerprint=fingerprint,
            text_layer_present=True,
            title=None,
            author=None,
            creator=None,
            producer=None,
            language=None,
        )
        page = CanonicalPage(
            page_number=None,
            page_kind="document",
            char_start=0,
            char_end=len(text),
            parse_status="succeeded",
            printed_page_label=None,
            width_pt=None,
            height_pt=None,
            rotation=0,
            warnings=[],
            metadata={
                "encoding": preflight.encoding or "utf-8",
                "bom_removed": preflight.bom_removed,
                "newlines_normalized": preflight.newlines_normalized,
                "block_strategy": TXT_BLOCK_STRATEGY,
            },
            blocks=_build_blocks(text),
        )
        return CanonicalDocument(
            ir_version=IR_VERSION,
            source_file_type="txt",
            mime_type=TXT_MEDIA_TYPE,
            metadata=metadata,
            canonical_text=text,
            pages=[page],
            warnings=list(preflight.warnings),
        )


__all__ = [
    "TXT_BLOCK_STRATEGY",
    "TXT_CANONICALIZATION_VERSION",
    "TXT_PARSER_ID",
    "TXT_PARSER_VERSION",
    "TxtParser",
]
