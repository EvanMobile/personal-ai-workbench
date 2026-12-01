"""M2 pure chunking engine.

No ORM, Session, M05 Runtime, persistence, or network dependency lives here.
"""

from app.modules.rag.chunking.contracts import (
    CanonicalChunk,
    ChunkStats,
    ChunkingConfig,
    ChunkingRequest,
    ChunkingResult,
    ChunkingWarning,
    SourceBlock,
    SourceSpan,
    actual_overlap_length,
    build_source_blocks,
    content_hash,
    shared_source_ranges,
)
from app.modules.rag.chunking.errors import (
    ChunkingConfigError,
    ChunkingError,
    ChunkingInvariantError,
    ChunkingRequestError,
    ChunkingUnsupported,
    ProviderUnavailable,
    TokenizerUnavailable,
)
from app.modules.rag.chunking.lengths import (
    CharacterLengthCounter,
    LengthCounter,
    TiktokenLengthCounter,
    TokenizerAdapter,
    load_tiktoken_length_counter,
    tiktoken_cache_path,
    verify_tiktoken_offline_cache,
)
from app.modules.rag.chunking.native import NativeFixedChunker, chunk_native_fixed
from app.modules.rag.chunking.registry import (
    PROVIDER_CAPABILITIES,
    get_chunking_adapter,
)

__all__ = [
    "CanonicalChunk",
    "CharacterLengthCounter",
    "ChunkStats",
    "ChunkingConfig",
    "ChunkingConfigError",
    "ChunkingError",
    "ChunkingInvariantError",
    "ChunkingRequest",
    "ChunkingRequestError",
    "ChunkingResult",
    "ChunkingUnsupported",
    "ChunkingWarning",
    "LengthCounter",
    "NativeFixedChunker",
    "PROVIDER_CAPABILITIES",
    "ProviderUnavailable",
    "SourceBlock",
    "SourceSpan",
    "TiktokenLengthCounter",
    "TokenizerAdapter",
    "TokenizerUnavailable",
    "actual_overlap_length",
    "build_source_blocks",
    "chunk_native_fixed",
    "content_hash",
    "get_chunking_adapter",
    "load_tiktoken_length_counter",
    "shared_source_ranges",
    "tiktoken_cache_path",
    "verify_tiktoken_offline_cache",
]
