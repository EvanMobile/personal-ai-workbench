"""Chunking provider registry and dependency boundary.

Only the Native Fixed provider is executable in this round.  LangChain is
declared in the capability matrix but its dependency is not installed or
approved; requesting it fails explicitly instead of silently falling back.
LlamaIndex remains contract-only.
"""

from __future__ import annotations

from app.modules.rag.chunking.errors import (
    ChunkingUnsupported,
    ProviderUnavailable,
)
from app.modules.rag.chunking.native import NativeFixedChunker

PROVIDER_CAPABILITIES: dict[str, frozenset[str]] = {
    "native": frozenset({"fixed"}),
    "langchain": frozenset({"fixed", "recursive"}),
    "llamaindex": frozenset(),
}


def get_chunking_adapter(provider_id: str, algorithm: str):
    """Return a provider adapter or raise an explicit dependency/ability error."""

    if provider_id not in PROVIDER_CAPABILITIES:
        raise ChunkingUnsupported(f"unknown chunking provider: {provider_id!r}")
    if provider_id == "llamaindex":
        raise ProviderUnavailable(
            "LlamaIndex is contract-only in M2; no provider is implemented"
        )
    if algorithm not in PROVIDER_CAPABILITIES[provider_id]:
        raise ChunkingUnsupported(
            f"provider {provider_id!r} does not support algorithm {algorithm!r}"
        )
    if provider_id == "native":
        return NativeFixedChunker()
    if provider_id == "langchain":
        raise ProviderUnavailable(
            "langchain-text-splitters / langchain-core are not installed or "
            "approved; LangChain Fixed/Recursive is blocked. No fallback "
            "provider is used."
        )
    raise ChunkingUnsupported(
        f"provider {provider_id!r} is declared but unavailable"
    )


__all__ = ["PROVIDER_CAPABILITIES", "get_chunking_adapter"]
