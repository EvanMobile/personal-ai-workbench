"""Native Fixed chunking provider.

Native Fixed is the dependency-free baseline: fixed character windows over the
canonical text, explicit overlap, and Workbench-verified Source Spans.  Token
mode is intentionally not silently approximated; it is rejected until the
tiktoken dependency/offline cache is approved.
"""

from __future__ import annotations

from typing import Any

from app.core.canonical_json import fingerprint
from app.modules.rag.chunking.contracts import (
    CanonicalChunk,
    ChunkingConfig,
    ChunkingRequest,
    ChunkingResult,
    ChunkStats,
    SourceSpan,
    content_hash,
)
from app.modules.rag.chunking.errors import (
    ChunkingInvariantError,
    ChunkingUnsupported,
)
from app.modules.rag.chunking.lengths import LengthCounter

NATIVE_PROVIDER_ID = "native"
NATIVE_PROVIDER_VERSION = "1"
NATIVE_ADAPTER_VERSION = "1"
STRATEGY_VERSION = "1"


def _mapped_content_type(block_types: set[str]) -> str:
    mapping = {
        "text": "text",
        "heading": "text",
        "list": "text",
        "code": "code",
        "table": "table",
        "figure": "figure",
        "unknown": "unknown",
    }
    mapped = {mapping.get(block_type, "unknown") for block_type in block_types}
    if not mapped:
        return "unknown"
    if len(mapped) == 1:
        return next(iter(mapped))
    return "mixed"


class NativeFixedChunker:
    provider_id = NATIVE_PROVIDER_ID
    provider_version = NATIVE_PROVIDER_VERSION
    adapter_version = NATIVE_ADAPTER_VERSION
    supported_algorithms = frozenset({"fixed"})

    def chunk(self, request: ChunkingRequest) -> ChunkingResult:
        if request.algorithm != "fixed":
            raise ChunkingUnsupported(
                "native provider supports only the 'fixed' algorithm"
            )
        if request.config.length_unit == "token":
            raise ChunkingUnsupported(
                "native token chunking is blocked: tiktoken is not installed "
                "and no offline tokenizer cache is configured; character "
                "fallback is forbidden"
            )
        if request.config.length_unit != "character":
            raise ChunkingUnsupported("unsupported length_unit")

        text = request.canonical_text
        if not text.strip():
            return self._result(request, ())

        chunk_size = request.config.chunk_size
        overlap = request.config.overlap
        step = chunk_size - overlap
        chunks: list[CanonicalChunk] = []
        start = 0
        ordinal = 1
        while start < len(text):
            end = min(start + chunk_size, len(text))
            chunk_text = text[start:end]
            if chunk_text.strip():
                chunks.append(
                    self._build_chunk(
                        request,
                        ordinal=ordinal,
                        char_start=start,
                        char_end=end,
                        chunk_text=chunk_text,
                    )
                )
                ordinal += 1
            if end == len(text):
                break
            start += step

        return self._result(request, tuple(chunks))

    def _build_chunk(
        self,
        request: ChunkingRequest,
        *,
        ordinal: int,
        char_start: int,
        char_end: int,
        chunk_text: str,
    ) -> CanonicalChunk:
        spans = self._source_spans(request, char_start, char_end, chunk_text)
        block_by_id = {block.block_id: block for block in request.blocks}
        block_ids = tuple(span.block_id for span in spans)
        block_types = {
            block_by_id[span.block_id].block_type for span in spans
        }
        page_numbers = [
            span.page_no for span in spans if span.page_no is not None
        ]
        heading_path = (
            tuple(block_by_id[spans[0].block_id].heading_path)
            if spans
            else ()
        )
        return CanonicalChunk(
            document_id=request.document_id,
            document_set_id=request.document_set_id,
            ordinal=ordinal,
            text=chunk_text,
            content_hash=content_hash(chunk_text),
            content_type=_mapped_content_type(block_types),
            page_start=min(page_numbers) if page_numbers else None,
            page_end=max(page_numbers) if page_numbers else None,
            char_start=char_start,
            char_end=char_end,
            char_range_mode="exact",
            source_spans=spans,
            length_count=request.length_counter.count(chunk_text),
            char_count=len(chunk_text),
            byte_size=len(chunk_text.encode("utf-8")),
            heading_path=heading_path,
            block_ids=block_ids,
        )

    def _source_spans(
        self,
        request: ChunkingRequest,
        char_start: int,
        char_end: int,
        chunk_text: str,
    ) -> tuple[SourceSpan, ...]:
        spans: list[SourceSpan] = []
        for block in sorted(request.blocks, key=lambda item: item.char_start):
            overlap_start = max(char_start, block.char_start)
            overlap_end = min(char_end, block.char_end)
            if overlap_start >= overlap_end:
                continue
            chunk_start = overlap_start - char_start
            chunk_end = overlap_end - char_start
            expected = request.canonical_text[overlap_start:overlap_end]
            actual = chunk_text[chunk_start:chunk_end]
            if expected != actual:
                raise ChunkingInvariantError(
                    "chunk source span content does not match canonical text"
                )
            spans.append(
                SourceSpan(
                    document_id=request.document_id,
                    block_id=block.block_id,
                    page_no=block.page_no,
                    char_start=overlap_start,
                    char_end=overlap_end,
                    chunk_char_start=chunk_start,
                    chunk_char_end=chunk_end,
                )
            )
        return tuple(spans)

    def _result(
        self, request: ChunkingRequest, chunks: tuple[CanonicalChunk, ...]
    ) -> ChunkingResult:
        config = request.config
        params = config.to_params()
        counter = request.length_counter
        length_total = sum(chunk.length_count for chunk in chunks)
        char_total = sum(chunk.char_count for chunk in chunks)
        byte_total = sum(chunk.byte_size for chunk in chunks)
        config_hash = fingerprint(
            {
                "provider_id": self.provider_id,
                "provider_version": self.provider_version,
                "adapter_version": self.adapter_version,
                "strategy": request.algorithm,
                "strategy_version": STRATEGY_VERSION,
                "length_unit": config.length_unit,
                "length_counter_id": counter.length_counter_id,
                "length_counter_version": counter.length_counter_version,
                "length_counter_config": dict(counter.config),
                "tokenizer_id": None,
                "tokenizer_version": None,
                "tokenizer_config": None,
                "params": params,
            }
        )
        stats = ChunkStats(
            total_chunks=len(chunks),
            length_count_total=length_total,
            char_count_total=char_total,
            byte_size_total=byte_total,
            avg_length=(length_total / len(chunks)) if chunks else 0.0,
        )
        return ChunkingResult(
            provider_id=self.provider_id,
            provider_version=self.provider_version,
            adapter_version=self.adapter_version,
            strategy=request.algorithm,
            strategy_version=STRATEGY_VERSION,
            length_unit=config.length_unit,
            length_counter_id=counter.length_counter_id,
            length_counter_version=counter.length_counter_version,
            length_counter_config=dict(counter.config),
            tokenizer_id=None,
            tokenizer_version=None,
            tokenizer_config=None,
            params=params,
            config_hash=config_hash,
            chunks=chunks,
            warnings=(),
            stats=stats,
        )


def chunk_native_fixed(
    request: ChunkingRequest,
) -> ChunkingResult:
    return NativeFixedChunker().chunk(request)


__all__ = [
    "NATIVE_ADAPTER_VERSION",
    "NATIVE_PROVIDER_ID",
    "NATIVE_PROVIDER_VERSION",
    "NativeFixedChunker",
    "chunk_native_fixed",
]
