"""Canonical chunking contracts for the pure M2 engine.

The chunker has no ORM/Session/M05 dependency.  It consumes a Canonical
Document projection plus explicit document identity and a LengthCounter, and
returns CanonicalChunk objects with verified Source Spans.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Any, Mapping

from app.modules.rag.chunking.errors import (
    ChunkingConfigError,
    ChunkingInvariantError,
    ChunkingRequestError,
)
from app.modules.rag.chunking.lengths import LengthCounter
from app.modules.rag.parser_contracts import (
    BLOCK_TYPES,
    CanonicalBlock,
    CanonicalDocument,
)

ALGORITHMS: frozenset[str] = frozenset({"fixed", "recursive"})
LENGTH_UNITS: frozenset[str] = frozenset({"character", "token"})
CONTENT_TYPES: frozenset[str] = frozenset(
    {"text", "code", "table", "figure", "mixed", "unknown"}
)
CHAR_RANGE_MODES: frozenset[str] = frozenset(
    {"exact", "non_contiguous", "unavailable"}
)

_HASH_RE = re.compile(r"[0-9a-f]{64}\Z")


def content_hash(text: str) -> str:
    """Stable content hash for a chunk's canonical text."""

    if not isinstance(text, str):
        raise TypeError("content_hash input must be str")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _hash_hex(value: Any, name: str) -> str:
    if not isinstance(value, str) or _HASH_RE.fullmatch(value) is None:
        raise ValueError(f"{name} must be 64 lowercase hexadecimal characters")
    return value


def _non_empty_str(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError(f"{name} must be a non-empty string")
    return value


@dataclass(frozen=True)
class ChunkingConfig:
    """Algorithm-independent chunking configuration."""

    chunk_size: int
    overlap: int = 0
    algorithm: str = "fixed"
    length_unit: str = "character"
    separators: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if isinstance(self.chunk_size, bool) or not isinstance(
            self.chunk_size, int
        ):
            raise ChunkingConfigError("chunk_size must be an int")
        if self.chunk_size <= 0:
            raise ChunkingConfigError("chunk_size must be > 0")
        if isinstance(self.overlap, bool) or not isinstance(self.overlap, int):
            raise ChunkingConfigError("overlap must be an int")
        if self.overlap < 0:
            raise ChunkingConfigError("overlap must be >= 0")
        if self.overlap >= self.chunk_size:
            raise ChunkingConfigError("overlap must be < chunk_size")
        if self.algorithm not in ALGORITHMS:
            raise ChunkingConfigError(
                f"algorithm must be one of {sorted(ALGORITHMS)}"
            )
        if self.length_unit not in LENGTH_UNITS:
            raise ChunkingConfigError(
                f"length_unit must be one of {sorted(LENGTH_UNITS)}"
            )
        if not isinstance(self.separators, tuple):
            raise ChunkingConfigError("separators must be a tuple")
        for index, separator in enumerate(self.separators):
            if not isinstance(separator, str):
                raise ChunkingConfigError(
                    f"separators[{index}] must be a str"
                )

    def to_params(self) -> dict[str, Any]:
        return {
            "algorithm": self.algorithm,
            "chunk_size": self.chunk_size,
            "overlap": self.overlap,
            "length_unit": self.length_unit,
            "separators": list(self.separators),
        }


@dataclass(frozen=True)
class SourceBlock:
    """Chunking input projection of an A4 CanonicalBlock.

    ``block_id`` is supplied by the caller.  A pure in-memory caller may use a
    deterministic pre-persistence key; B3-E persistence must replace it with
    the real ``rblk_...`` ID.
    """

    block_id: str
    ordinal: int
    block_type: str
    text: str
    page_no: int | None
    char_start: int
    char_end: int
    heading_path: tuple[str, ...] = ()
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _non_empty_str(self.block_id, "block_id")
        if isinstance(self.ordinal, bool) or not isinstance(self.ordinal, int):
            raise ValueError("block ordinal must be an int")
        if self.ordinal < 1:
            raise ValueError("block ordinal must be >= 1")
        if self.block_type not in BLOCK_TYPES:
            raise ValueError(f"unsupported block_type: {self.block_type}")
        if not isinstance(self.text, str):
            raise ValueError("block text must be a str")
        if self.page_no is not None:
            if isinstance(self.page_no, bool) or not isinstance(
                self.page_no, int
            ):
                raise ValueError("page_no must be an int or null")
            if self.page_no < 1:
                raise ValueError("page_no must be >= 1 when present")
        for name in ("char_start", "char_end"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(f"{name} must be an int")
            if value < 0:
                raise ValueError(f"{name} must be >= 0")
        if self.char_end < self.char_start:
            raise ValueError("block char_end must be >= char_start")
        if len(self.text) != self.char_end - self.char_start:
            raise ValueError(
                "block text length must equal char_end - char_start"
            )
        if not isinstance(self.heading_path, (list, tuple)):
            raise ValueError("heading_path must be a list/tuple of strings")
        for index, heading in enumerate(self.heading_path):
            if not isinstance(heading, str):
                raise ValueError(
                    f"heading_path[{index}] must be a string"
                )
        object.__setattr__(self, "heading_path", tuple(self.heading_path))
        if not isinstance(self.metadata, Mapping):
            raise ValueError("block metadata must be a mapping")

    @classmethod
    def from_canonical_block(
        cls,
        document_id: str,
        block: CanonicalBlock,
        *,
        page_no: int | None,
        block_id: str | None = None,
    ) -> "SourceBlock":
        return cls(
            block_id=block_id or f"{document_id}#block-{block.ordinal}",
            ordinal=block.ordinal,
            block_type=block.type,
            text=block.content,
            page_no=page_no,
            char_start=block.char_start,
            char_end=block.char_end,
            heading_path=tuple(block.heading_path),
            metadata=dict(block.metadata),
        )


def build_source_blocks(
    document_id: str,
    document: CanonicalDocument,
    *,
    block_ids: Mapping[int, str] | None = None,
) -> tuple[SourceBlock, ...]:
    """Project a CanonicalDocument into SourceBlocks.

    ``block_ids`` may map canonical ordinals to persisted ``rblk_...`` IDs.
    Without a mapping, deterministic local keys are generated for pure tests.
    """

    blocks: list[SourceBlock] = []
    for page in document.pages:
        page_no = page.page_number if page.page_kind == "physical" else None
        for block in page.blocks:
            blocks.append(
                SourceBlock.from_canonical_block(
                    document_id,
                    block,
                    page_no=page_no,
                    block_id=(
                        block_ids.get(block.ordinal)
                        if block_ids is not None
                        else None
                    ),
                )
            )
    return tuple(blocks)


@dataclass(frozen=True)
class SourceSpan:
    """A verified source range for one chunk fragment."""

    document_id: str
    block_id: str
    page_no: int | None
    char_start: int
    char_end: int
    chunk_char_start: int
    chunk_char_end: int

    def __post_init__(self) -> None:
        _non_empty_str(self.document_id, "source span document_id")
        _non_empty_str(self.block_id, "source span block_id")
        if self.page_no is not None:
            if isinstance(self.page_no, bool) or not isinstance(
                self.page_no, int
            ):
                raise ValueError("source span page_no must be int or null")
            if self.page_no < 1:
                raise ValueError("source span page_no must be >= 1")
        for name in ("char_start", "char_end", "chunk_char_start", "chunk_char_end"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(f"source span {name} must be an int")
            if value < 0:
                raise ValueError(f"source span {name} must be >= 0")
        if self.char_end <= self.char_start:
            raise ValueError("source span char_end must be > char_start")
        if self.chunk_char_end <= self.chunk_char_start:
            raise ValueError(
                "source span chunk_char_end must be > chunk_char_start"
            )
        if (self.char_end - self.char_start) != (
            self.chunk_char_end - self.chunk_char_start
        ):
            raise ValueError(
                "source span document and chunk ranges must have equal length"
            )


@dataclass(frozen=True)
class CanonicalChunk:
    """Provider-neutral chunk contract from M2 Design v1.2.0."""

    document_id: str
    document_set_id: str
    ordinal: int
    text: str
    content_hash: str
    content_type: str
    page_start: int | None
    page_end: int | None
    char_start: int | None
    char_end: int | None
    char_range_mode: str
    source_spans: tuple[SourceSpan, ...]
    length_count: int
    char_count: int
    byte_size: int
    heading_path: tuple[str, ...]
    block_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        _non_empty_str(self.document_id, "chunk document_id")
        _non_empty_str(self.document_set_id, "chunk document_set_id")
        if isinstance(self.ordinal, bool) or not isinstance(self.ordinal, int):
            raise ValueError("chunk ordinal must be an int")
        if self.ordinal < 1:
            raise ValueError("chunk ordinal must be >= 1")
        if not isinstance(self.text, str) or not self.text:
            raise ValueError("chunk text must be a non-empty string")
        _hash_hex(self.content_hash, "chunk content_hash")
        if content_hash(self.text) != self.content_hash:
            raise ChunkingInvariantError(
                "chunk content_hash does not match SHA256(UTF-8(text))"
            )
        if self.content_type not in CONTENT_TYPES:
            raise ValueError(
                f"content_type must be one of {sorted(CONTENT_TYPES)}"
            )
        if self.char_range_mode not in CHAR_RANGE_MODES:
            raise ValueError(
                f"char_range_mode must be one of {sorted(CHAR_RANGE_MODES)}"
            )
        if self.char_range_mode == "exact":
            if self.char_start is None or self.char_end is None:
                raise ValueError("exact chunks require char_start/char_end")
            if self.char_end <= self.char_start:
                raise ValueError("exact chunk char_end must be > char_start")
            if (self.char_end - self.char_start) != len(self.text):
                raise ValueError(
                    "exact chunk range length must equal len(text)"
                )
        if not isinstance(self.source_spans, tuple):
            raise ValueError("source_spans must be a tuple")
        previous_chunk_end = -1
        seen_blocks: set[str] = set()
        for index, span in enumerate(self.source_spans):
            if not isinstance(span, SourceSpan):
                raise ValueError(f"source_spans[{index}] must be a SourceSpan")
            if span.document_id != self.document_id:
                raise ValueError("source span document_id must match chunk")
            if span.chunk_char_end > len(self.text):
                raise ValueError(
                    "source span chunk range exceeds chunk text"
                )
            if self.char_range_mode == "exact":
                if span.char_start - self.char_start != span.chunk_char_start:
                    raise ChunkingInvariantError(
                        "source span document/chunk coordinate mismatch: "
                        "char_start - chunk.char_start must equal "
                        "span.chunk_char_start"
                    )
                if span.char_end - self.char_start != span.chunk_char_end:
                    raise ChunkingInvariantError(
                        "source span document/chunk coordinate mismatch: "
                        "char_end - chunk.char_start must equal "
                        "span.chunk_char_end"
                    )
            if span.chunk_char_start < previous_chunk_end:
                raise ValueError(
                    "source spans must be ordered and non-overlapping"
                )
            previous_chunk_end = span.chunk_char_end
            if span.block_id in seen_blocks:
                raise ValueError("duplicate block_id in source_spans")
            seen_blocks.add(span.block_id)
        if not isinstance(self.block_ids, tuple):
            raise ValueError("block_ids must be a tuple")
        if len(set(self.block_ids)) != len(self.block_ids):
            raise ValueError("block_ids must not contain duplicates")
        if set(self.block_ids) != seen_blocks:
            raise ValueError(
                "block_ids must exactly match source span block_id values"
            )
        if not isinstance(self.heading_path, (list, tuple)):
            raise ValueError("heading_path must be a list/tuple of strings")
        for index, heading in enumerate(self.heading_path):
            if not isinstance(heading, str):
                raise ValueError(
                    f"heading_path[{index}] must be a string"
                )
        object.__setattr__(self, "heading_path", tuple(self.heading_path))
        if self.page_start is not None or self.page_end is not None:
            if self.page_start is None or self.page_end is None:
                raise ValueError(
                    "page_start/page_end must both be null or both be set"
                )
            if self.page_start < 1 or self.page_end < self.page_start:
                raise ValueError("invalid page_start/page_end")
        if self.length_count < 0:
            raise ValueError("length_count must be >= 0")
        if self.char_count != len(self.text):
            raise ValueError("char_count must equal len(text)")
        if self.byte_size != len(self.text.encode("utf-8")):
            raise ValueError("byte_size must equal UTF-8 byte length")


@dataclass(frozen=True)
class ChunkingWarning:
    code: str
    message: str


@dataclass(frozen=True)
class ChunkStats:
    total_chunks: int
    length_count_total: int
    char_count_total: int
    byte_size_total: int
    avg_length: float


@dataclass(frozen=True)
class ChunkingResult:
    provider_id: str
    provider_version: str
    adapter_version: str
    strategy: str
    strategy_version: str
    length_unit: str
    length_counter_id: str
    length_counter_version: str
    length_counter_config: Mapping[str, Any]
    tokenizer_id: str | None
    tokenizer_version: str | None
    tokenizer_config: Mapping[str, Any] | None
    params: Mapping[str, Any]
    config_hash: str
    chunks: tuple[CanonicalChunk, ...]
    warnings: tuple[ChunkingWarning, ...]
    stats: ChunkStats

    def __post_init__(self) -> None:
        _hash_hex(self.config_hash, "config_hash")
        if self.length_unit not in LENGTH_UNITS:
            raise ValueError("invalid result length_unit")
        if self.strategy not in ALGORITHMS:
            raise ValueError("invalid result strategy")
        if not isinstance(self.chunks, tuple):
            raise ValueError("chunks must be a tuple")
        expected_ordinals = list(range(1, len(self.chunks) + 1))
        if [chunk.ordinal for chunk in self.chunks] != expected_ordinals:
            raise ValueError("chunks must have contiguous ordinals 1..N")
        if self.stats.total_chunks != len(self.chunks):
            raise ValueError("stats.total_chunks must equal len(chunks)")


@dataclass(frozen=True)
class ChunkingRequest:
    document_id: str
    document_set_id: str
    canonical_text: str
    blocks: tuple[SourceBlock, ...]
    algorithm: str
    config: ChunkingConfig
    length_counter: LengthCounter

    def __post_init__(self) -> None:
        _non_empty_str(self.document_id, "document_id")
        _non_empty_str(self.document_set_id, "document_set_id")
        if not isinstance(self.canonical_text, str):
            raise ChunkingRequestError("canonical_text must be a str")
        if self.algorithm not in ALGORITHMS:
            raise ChunkingRequestError(
                f"algorithm must be one of {sorted(ALGORITHMS)}"
            )
        if not isinstance(self.config, ChunkingConfig):
            raise ChunkingRequestError("config must be a ChunkingConfig")
        if self.config.algorithm != self.algorithm:
            raise ChunkingRequestError(
                "request algorithm must equal config.algorithm"
            )
        if self.length_counter.length_unit != self.config.length_unit:
            raise ChunkingRequestError(
                "length_counter.length_unit must equal config.length_unit"
            )
        if not isinstance(self.blocks, (list, tuple)):
            raise ChunkingRequestError("blocks must be a sequence")
        object.__setattr__(self, "blocks", tuple(self.blocks))
        seen_ids: set[str] = set()
        seen_ordinals: set[int] = set()
        for index, block in enumerate(self.blocks):
            if not isinstance(block, SourceBlock):
                raise ChunkingRequestError(
                    f"blocks[{index}] must be a SourceBlock"
                )
            if block.block_id in seen_ids:
                raise ChunkingRequestError("duplicate block_id")
            if block.ordinal in seen_ordinals:
                raise ChunkingRequestError("duplicate block ordinal")
            seen_ids.add(block.block_id)
            seen_ordinals.add(block.ordinal)
            if block.char_end > len(self.canonical_text):
                raise ChunkingRequestError(
                    "block char range exceeds canonical_text"
                )
            if (
                self.canonical_text[block.char_start : block.char_end]
                != block.text
            ):
                raise ChunkingRequestError(
                    f"block {block.block_id} text does not match canonical text"
                )

        # Non-empty Block ranges must not overlap.  Zero-length Blocks and
        # separator gaps are allowed.
        non_empty_blocks = sorted(
            (
                block
                for block in self.blocks
                if block.char_end > block.char_start
            ),
            key=lambda block: (block.char_start, block.char_end),
        )
        previous_end = -1
        for block in non_empty_blocks:
            if block.char_start < previous_end:
                raise ChunkingRequestError(
                    f"block ranges overlap: {block.block_id}"
                )
            previous_end = block.char_end

    @classmethod
    def from_document(
        cls,
        *,
        document_id: str,
        document_set_id: str,
        document: CanonicalDocument,
        config: ChunkingConfig,
        length_counter: LengthCounter,
        block_ids: Mapping[int, str] | None = None,
    ) -> "ChunkingRequest":
        return cls(
            document_id=document_id,
            document_set_id=document_set_id,
            canonical_text=document.canonical_text,
            blocks=build_source_blocks(
                document_id, document, block_ids=block_ids
            ),
            algorithm=config.algorithm,
            config=config,
            length_counter=length_counter,
        )


def shared_source_ranges(
    previous: CanonicalChunk, current: CanonicalChunk
) -> tuple[tuple[int, int], ...]:
    """Intersect two chunks' Source Spans on the original document.

    Only ranges from the same document and block are returned; inserted
    separators are not fabricated as shared source.  Multiple disjoint
    intersections remain separate.
    """

    if previous.document_id != current.document_id:
        return ()
    ranges: set[tuple[int, int]] = set()
    for left in previous.source_spans:
        for right in current.source_spans:
            if left.block_id != right.block_id:
                continue
            start = max(left.char_start, right.char_start)
            end = min(left.char_end, right.char_end)
            if start < end:
                ranges.add((start, end))
    return tuple(sorted(ranges))


def actual_overlap_length(
    previous: CanonicalChunk,
    current: CanonicalChunk,
    canonical_text: str,
    length_counter: LengthCounter,
) -> int:
    """Derive shared source length using the current LengthCounter."""

    return sum(
        length_counter.count(canonical_text[start:end])
        for start, end in shared_source_ranges(previous, current)
    )


__all__ = [
    "ALGORITHMS",
    "CHAR_RANGE_MODES",
    "CONTENT_TYPES",
    "LENGTH_UNITS",
    "CanonicalChunk",
    "ChunkStats",
    "ChunkingConfig",
    "ChunkingRequest",
    "ChunkingResult",
    "ChunkingWarning",
    "SourceBlock",
    "SourceSpan",
    "actual_overlap_length",
    "build_source_blocks",
    "content_hash",
    "shared_source_ranges",
]
