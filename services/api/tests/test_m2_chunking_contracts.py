"""M2 pure chunking contract and dependency-boundary tests.

Run with ``--noconftest``; no database, migrations, or network.
"""

from __future__ import annotations

import hashlib
import sys
import types
from dataclasses import dataclass

import pytest

from app.modules.rag.chunking import (
    CanonicalChunk,
    CharacterLengthCounter,
    ChunkingConfig,
    ChunkingConfigError,
    ChunkingInvariantError,
    ChunkingRequest,
    ChunkingRequestError,
    ChunkingUnsupported,
    NativeFixedChunker,
    ProviderUnavailable,
    SourceBlock,
    SourceSpan,
    TiktokenLengthCounter,
    TokenizerUnavailable,
    content_hash,
    get_chunking_adapter,
    load_tiktoken_length_counter,
    tiktoken_cache_path,
    verify_tiktoken_offline_cache,
)
from app.modules.rag.chunking.lengths import (
    TIKTOKEN_ENCODING_CONTRACTS,
    TiktokenEncodingContract,
)


@dataclass(frozen=True)
class _TokenCounter:
    """Deterministic test token counter; never used as a real tiktoken result."""

    length_counter_id: str = "test-token"
    length_counter_version: str = "1"
    length_unit: str = "token"
    config: dict = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        object.__setattr__(self, "config", {})

    def count(self, text: str) -> int:
        return len(text)


def _block(text: str = "abcdef") -> SourceBlock:
    return SourceBlock(
        block_id="b1",
        ordinal=1,
        block_type="text",
        text=text,
        page_no=None,
        char_start=0,
        char_end=len(text),
    )


def _request(*, config: ChunkingConfig, counter=None) -> ChunkingRequest:
    return ChunkingRequest(
        document_id="rdoc_m2",
        document_set_id="rdset_m2",
        canonical_text="abcdef",
        blocks=(_block(),),
        algorithm=config.algorithm,
        config=config,
        length_counter=counter or CharacterLengthCounter(),
    )


def test_character_length_counter_uses_code_points() -> None:
    counter = CharacterLengthCounter()
    assert counter.count("abc") == 3
    assert counter.count("第一章") == 3
    assert counter.count("A😀B") == 3
    assert counter.length_counter_id == "character-counter"


def test_content_hash_is_stable_sha256_of_utf8() -> None:
    assert content_hash("abc") == content_hash("abc")
    assert content_hash("abc") != content_hash("abd")
    assert len(content_hash("第一章")) == 64


class _WordTokenizer:
    tokenizer_id = "test-word"
    tokenizer_version = "1"
    config = {}

    def encode(self, text: str) -> list[int]:
        return [len(word) for word in text.split()]

    def decode(self, tokens: list[int]) -> str:  # pragma: no cover
        raise NotImplementedError


def test_token_length_counter_uses_tokenizer_not_character_length() -> None:
    counter = TiktokenLengthCounter(tokenizer=_WordTokenizer())
    text = "a bb ccc"
    assert counter.length_unit == "token"
    assert counter.count(text) == 3
    assert counter.count(text) != len(text)


def _install_synthetic_contract(
    monkeypatch, content: bytes, name: str = "test_encoding"
) -> str:
    contract = TiktokenEncodingContract(
        encoding_name=name,
        blob_url=f"https://example.invalid/{name}.tiktoken",
        expected_sha256=hashlib.sha256(content).hexdigest(),
    )
    monkeypatch.setitem(TIKTOKEN_ENCODING_CONTRACTS, name, contract)
    return name


def test_real_tiktoken_encodings_stay_blocked_without_trusted_hash(
    tmp_path,
) -> None:
    # The local environment has no verified 0.14.0 expected SHA-256 for these
    # encodings; existence of a cache file alone must not unblock them.
    for encoding_name in ("cl100k_base", "o200k_base"):
        with pytest.raises(
            TokenizerUnavailable, match="trusted expected SHA-256"
        ):
            verify_tiktoken_offline_cache(
                encoding_name, cache_dir=tmp_path
            )


def test_synthetic_contract_cache_integrity_logic(
    monkeypatch, tmp_path
) -> None:
    content = b"synthetic-valid-cache"
    name = _install_synthetic_contract(monkeypatch, content)
    path = tiktoken_cache_path(name, cache_dir=tmp_path)

    with pytest.raises(TokenizerUnavailable, match="missing"):
        verify_tiktoken_offline_cache(name, cache_dir=tmp_path)

    path.write_bytes(b"")
    with pytest.raises(TokenizerUnavailable, match="empty"):
        verify_tiktoken_offline_cache(name, cache_dir=tmp_path)

    path.write_bytes(b"corrupt")
    with pytest.raises(TokenizerUnavailable, match="SHA-256 mismatch"):
        verify_tiktoken_offline_cache(name, cache_dir=tmp_path)

    path.write_bytes(content)
    assert verify_tiktoken_offline_cache(name, cache_dir=tmp_path) == path


def test_tiktoken_cache_verifier_rejects_unknown_encoding(tmp_path) -> None:
    with pytest.raises(TokenizerUnavailable, match="cannot reliably verify"):
        verify_tiktoken_offline_cache("unknown-encoding", cache_dir=tmp_path)


def test_loader_missing_cache_never_enters_get_encoding(
    monkeypatch, tmp_path
) -> None:
    name = _install_synthetic_contract(monkeypatch, b"expected-content")
    calls: list[str] = []
    fake_tiktoken = types.SimpleNamespace(
        get_encoding=lambda requested: calls.append(requested)
    )
    monkeypatch.setitem(sys.modules, "tiktoken", fake_tiktoken)
    monkeypatch.setenv("TIKTOKEN_CACHE_DIR", str(tmp_path))
    monkeypatch.delenv("DATA_GYM_CACHE_DIR", raising=False)

    with pytest.raises(TokenizerUnavailable, match="cache"):
        load_tiktoken_length_counter(name)

    # get_encoding() is the path that may trigger a download; it must not run.
    assert calls == []


def test_loader_corrupt_cache_never_enters_get_encoding(
    monkeypatch, tmp_path
) -> None:
    content = b"expected-content"
    name = _install_synthetic_contract(monkeypatch, content)
    path = tiktoken_cache_path(name, cache_dir=tmp_path)
    path.write_bytes(b"corrupt-cache")
    calls: list[str] = []
    fake_tiktoken = types.SimpleNamespace(
        get_encoding=lambda requested: calls.append(requested)
    )
    monkeypatch.setitem(sys.modules, "tiktoken", fake_tiktoken)
    monkeypatch.setenv("TIKTOKEN_CACHE_DIR", str(tmp_path))
    monkeypatch.delenv("DATA_GYM_CACHE_DIR", raising=False)

    with pytest.raises(TokenizerUnavailable, match="SHA-256 mismatch"):
        load_tiktoken_length_counter(name)

    assert calls == []


def test_loader_valid_synthetic_cache_enters_get_encoding(
    monkeypatch, tmp_path
) -> None:
    content = b"expected-content"
    name = _install_synthetic_contract(monkeypatch, content)
    tiktoken_cache_path(name, cache_dir=tmp_path).write_bytes(content)
    calls: list[str] = []
    fake_tiktoken = types.SimpleNamespace(
        get_encoding=lambda requested: calls.append(requested) or object()
    )
    monkeypatch.setitem(sys.modules, "tiktoken", fake_tiktoken)
    monkeypatch.setenv("TIKTOKEN_CACHE_DIR", str(tmp_path))
    monkeypatch.delenv("DATA_GYM_CACHE_DIR", raising=False)

    counter = load_tiktoken_length_counter(name)

    assert calls == [name]
    assert counter.length_unit == "token"


def test_native_token_mode_is_rejected_without_character_fallback() -> None:
    config = ChunkingConfig(
        chunk_size=3, overlap=0, length_unit="token"
    )
    request = _request(config=config, counter=_TokenCounter())

    with pytest.raises(ChunkingUnsupported, match="token"):
        NativeFixedChunker().chunk(request)


def test_registry_native_fixed_and_explicit_blocked_providers() -> None:
    assert isinstance(
        get_chunking_adapter("native", "fixed"), NativeFixedChunker
    )

    with pytest.raises(ProviderUnavailable, match="langchain"):
        get_chunking_adapter("langchain", "fixed")
    with pytest.raises(ProviderUnavailable, match="langchain"):
        get_chunking_adapter("langchain", "recursive")
    with pytest.raises(ProviderUnavailable, match="contract-only"):
        get_chunking_adapter("llamaindex", "fixed")
    with pytest.raises(ChunkingUnsupported):
        get_chunking_adapter("native", "recursive")
    with pytest.raises(ChunkingUnsupported):
        get_chunking_adapter("unknown", "fixed")


def test_invalid_configs_are_rejected() -> None:
    for kwargs in (
        {"chunk_size": 0},
        {"chunk_size": -1},
        {"chunk_size": 4, "overlap": -1},
        {"chunk_size": 4, "overlap": 4},
        {"chunk_size": 4, "overlap": 5},
        {"chunk_size": 4, "algorithm": "semantic"},
        {"chunk_size": 4, "length_unit": "word"},
        {"chunk_size": 4, "separators": ["\n"]},
    ):
        with pytest.raises(ChunkingConfigError):
            ChunkingConfig(**kwargs)


def test_request_rejects_block_text_mismatch_and_duplicate_blocks() -> None:
    config = ChunkingConfig(chunk_size=3)
    with pytest.raises(ValueError, match="text"):
        ChunkingRequest(
            document_id="rdoc",
            document_set_id="rdset",
            canonical_text="abcdef",
            blocks=(
                SourceBlock(
                    block_id="b1",
                    ordinal=1,
                    block_type="text",
                    text="abd",
                    page_no=None,
                    char_start=0,
                    char_end=3,
                ),
            ),
            algorithm="fixed",
            config=config,
            length_counter=CharacterLengthCounter(),
        )

    block = _block()
    with pytest.raises(ValueError, match="duplicate block_id"):
        ChunkingRequest(
            document_id="rdoc",
            document_set_id="rdset",
            canonical_text="abcdef",
            blocks=(block, block),
            algorithm="fixed",
            config=config,
            length_counter=CharacterLengthCounter(),
        )


def test_request_rejects_overlapping_non_empty_blocks() -> None:
    text = "abcd"
    blocks = (
        SourceBlock("b1", 1, "text", "abc", None, 0, 3),
        SourceBlock("b2", 2, "text", "bcd", None, 1, 4),
    )

    with pytest.raises(ChunkingRequestError, match="overlap"):
        ChunkingRequest(
            document_id="rdoc",
            document_set_id="rdset",
            canonical_text=text,
            blocks=blocks,
            algorithm="fixed",
            config=ChunkingConfig(chunk_size=2),
            length_counter=CharacterLengthCounter(),
        )


def test_request_allows_zero_length_blocks_and_separator_gaps() -> None:
    text = "abc\ndef"
    blocks = (
        SourceBlock("b1", 1, "text", "abc", None, 0, 3),
        SourceBlock("empty", 2, "text", "", None, 3, 3),
        SourceBlock("b2", 3, "text", "def", None, 4, 7),
    )

    request = ChunkingRequest(
        document_id="rdoc",
        document_set_id="rdset",
        canonical_text=text,
        blocks=blocks,
        algorithm="fixed",
        config=ChunkingConfig(chunk_size=3),
        length_counter=CharacterLengthCounter(),
    )
    assert [block.block_id for block in request.blocks] == [
        "b1",
        "empty",
        "b2",
    ]


def test_exact_chunk_rejects_inconsistent_source_span_coordinates() -> None:
    span = SourceSpan(
        document_id="rdoc",
        block_id="b1",
        page_no=None,
        char_start=10,
        char_end=13,
        chunk_char_start=1,
        chunk_char_end=4,
    )

    with pytest.raises(ChunkingInvariantError, match="coordinate mismatch"):
        CanonicalChunk(
            document_id="rdoc",
            document_set_id="rdset",
            ordinal=1,
            text="abcd",
            content_hash=content_hash("abcd"),
            content_type="text",
            page_start=None,
            page_end=None,
            char_start=10,
            char_end=14,
            char_range_mode="exact",
            source_spans=(span,),
            length_count=4,
            char_count=4,
            byte_size=4,
            heading_path=(),
            block_ids=("b1",),
        )
