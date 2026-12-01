"""M2 chunking core errors.

These are algorithm/contract errors, not persistence or execution errors.
"""

from __future__ import annotations


class ChunkingError(RuntimeError):
    """Base error for the pure chunking engine."""


class ChunkingConfigError(ChunkingError, ValueError):
    """A chunking configuration is invalid."""


class ChunkingRequestError(ChunkingError, ValueError):
    """A ChunkingRequest violates the canonical input contract."""


class ChunkingInvariantError(ChunkingError):
    """A chunk or Source Span failed content/range verification."""


class ChunkingUnsupported(ChunkingError):
    """The requested provider/algorithm/length unit is not implemented."""


class ProviderUnavailable(ChunkingError):
    """A provider's external dependency is not installed or approved."""


class TokenizerUnavailable(ChunkingError):
    """A tokenizer is not installed, not cached offline, or failed to load."""
