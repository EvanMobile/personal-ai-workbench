"""Length counters and tokenizer boundaries for M2 chunking.

Character mode is dependency-free.  Token mode requires a real
``TokenizerAdapter``; this module does not fall back to character counting.
The tiktoken loader refuses to download encoding data implicitly: a local
cache must be configured explicitly.
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping, Protocol

from app.modules.rag.chunking.errors import TokenizerUnavailable

TIKTOKEN_VERSION = "0.14.0"
TIKTOKEN_ENCODING_NAME = "cl100k_base"


@dataclass(frozen=True)
class TiktokenEncodingContract:
    """Offline integrity contract for one tiktoken encoding.

    ``expected_sha256=None`` means the local environment could not verify the
    required tiktoken version's content hash.  Such an encoding stays blocked;
    a cache file must never be trusted based on its name alone.
    """

    encoding_name: str
    blob_url: str
    expected_sha256: str | None = None

    def __post_init__(self) -> None:
        if not self.encoding_name or not self.blob_url:
            raise ValueError("encoding_name and blob_url must be non-empty")
        if self.expected_sha256 is not None:
            value = self.expected_sha256
            if (
                not isinstance(value, str)
                or len(value) != 64
                or any(char not in "0123456789abcdef" for char in value)
            ):
                raise ValueError(
                    "expected_sha256 must be 64 lowercase hex characters"
                )


# URLs are taken from the locally cached tiktoken 0.12.0 source.  The required
# tiktoken version is 0.14.0, and no 0.14.0 artifact is available locally, so
# the expected content SHA-256 values remain unverified and BLOCKED.  Do not
# copy the 0.12.0 hashes as if they were 0.14.0.
TIKTOKEN_ENCODING_CONTRACTS: dict[str, TiktokenEncodingContract] = {
    "cl100k_base": TiktokenEncodingContract(
        encoding_name="cl100k_base",
        blob_url=(
            "https://openaipublic.blob.core.windows.net/encodings/"
            "cl100k_base.tiktoken"
        ),
        expected_sha256=None,
    ),
    "o200k_base": TiktokenEncodingContract(
        encoding_name="o200k_base",
        blob_url=(
            "https://openaipublic.blob.core.windows.net/encodings/"
            "o200k_base.tiktoken"
        ),
        expected_sha256=None,
    ),
}

# Kept for callers that only need the URL; not an integrity guarantee.
TIKTOKEN_ENCODING_URLS: dict[str, str] = {
    name: contract.blob_url
    for name, contract in TIKTOKEN_ENCODING_CONTRACTS.items()
}


class LengthCounter(Protocol):
    length_counter_id: str
    length_counter_version: str
    length_unit: str
    config: Mapping[str, Any]

    def count(self, text: str) -> int: ...


class TokenizerAdapter(Protocol):
    tokenizer_id: str
    tokenizer_version: str
    config: Mapping[str, Any]

    def encode(self, text: str) -> list[int]: ...
    def decode(self, tokens: list[int]) -> str: ...


@dataclass(frozen=True)
class CharacterLengthCounter:
    """Python Unicode code point length; never a tokenizer."""

    length_counter_id: str = "character-counter"
    length_counter_version: str = "1"
    length_unit: str = "character"
    config: Mapping[str, Any] = field(default_factory=dict)

    def count(self, text: str) -> int:
        if not isinstance(text, str):
            raise TypeError("length counter input must be str")
        return len(text)


@dataclass
class _TiktokenAdapter:
    encoding: Any
    encoding_name: str
    tokenizer_id: str = "tiktoken"
    tokenizer_version: str = TIKTOKEN_VERSION
    config: Mapping[str, Any] = field(default_factory=dict)

    def encode(self, text: str) -> list[int]:
        return list(self.encoding.encode(text))

    def decode(self, tokens: list[int]) -> str:
        return self.encoding.decode(tokens)


@dataclass(frozen=True)
class TiktokenLengthCounter:
    """Token length counter backed by a real TokenizerAdapter."""

    tokenizer: TokenizerAdapter
    encoding_name: str = TIKTOKEN_ENCODING_NAME
    length_counter_id: str = "tiktoken"
    length_counter_version: str = TIKTOKEN_VERSION
    length_unit: str = "token"
    config: Mapping[str, Any] = field(default_factory=dict)

    def count(self, text: str) -> int:
        if not isinstance(text, str):
            raise TypeError("length counter input must be str")
        return len(self.tokenizer.encode(text))


def _resolve_tiktoken_cache_dir(cache_dir: str | Path | None) -> Path:
    if cache_dir is not None:
        return Path(cache_dir)
    configured = os.environ.get("TIKTOKEN_CACHE_DIR") or os.environ.get(
        "DATA_GYM_CACHE_DIR"
    )
    if not configured:
        raise TokenizerUnavailable(
            "tiktoken offline cache is not configured; refusing implicit "
            "network download. Set TIKTOKEN_CACHE_DIR or explicitly "
            "allow_download=True after approval."
        )
    return Path(configured)


def tiktoken_cache_path(
    encoding_name: str = TIKTOKEN_ENCODING_NAME,
    *,
    cache_dir: str | Path | None = None,
) -> Path:
    """Return the expected tiktoken cache file for a known encoding.

    The blob URLs are recorded from locally available tiktoken 0.12.0 source.
    The SHA-1 URL-derived cache filename convention has not been independently
    verified against tiktoken 0.14.0 source or artifacts.  The required
    version is 0.14.0; real encodings (``cl100k_base``, ``o200k_base``) remain
    blocked because their trusted expected SHA-256 values are ``None`` until a
    verified 0.14.0 integrity contract is available.  Unknown encodings cannot
    be verified reliably and are rejected.
    """

    contract = TIKTOKEN_ENCODING_CONTRACTS.get(encoding_name)
    if contract is None:
        raise TokenizerUnavailable(
            f"cannot reliably verify an offline tiktoken cache for "
            f"encoding {encoding_name!r}"
        )
    base = _resolve_tiktoken_cache_dir(cache_dir)
    return base / hashlib.sha1(contract.blob_url.encode("utf-8")).hexdigest()


def verify_tiktoken_offline_cache(
    encoding_name: str = TIKTOKEN_ENCODING_NAME,
    *,
    cache_dir: str | Path | None = None,
) -> Path:
    """Verify the actual cache file content against a trusted SHA-256.

    The URL-derived cache *filename* is not an integrity guarantee.  The file
    must exist, be non-empty, be readable, and match the contract's trusted
    content SHA-256.  Nothing is deleted, repaired, or downloaded here.
    """

    contract = TIKTOKEN_ENCODING_CONTRACTS.get(encoding_name)
    if contract is None:
        raise TokenizerUnavailable(
            f"cannot reliably verify an offline tiktoken cache for "
            f"encoding {encoding_name!r}"
        )
    if contract.expected_sha256 is None:
        raise TokenizerUnavailable(
            f"trusted expected SHA-256 for tiktoken encoding "
            f"{encoding_name!r} is unavailable for version {TIKTOKEN_VERSION}; "
            "offline integrity cannot be verified and the encoding stays "
            "blocked"
        )

    path = tiktoken_cache_path(encoding_name, cache_dir=cache_dir)
    if not path.is_file():
        raise TokenizerUnavailable(
            f"tiktoken encoding cache file is missing for {encoding_name!r}: "
            f"{path.name}; refusing implicit network download"
        )
    try:
        content = path.read_bytes()
    except OSError as exc:
        raise TokenizerUnavailable(
            f"failed to read tiktoken encoding cache for {encoding_name!r}"
        ) from exc
    if not content:
        raise TokenizerUnavailable(
            f"tiktoken encoding cache file is empty for {encoding_name!r}"
        )
    actual_sha256 = hashlib.sha256(content).hexdigest()
    if actual_sha256 != contract.expected_sha256:
        raise TokenizerUnavailable(
            f"tiktoken encoding cache SHA-256 mismatch for {encoding_name!r}; "
            "refusing implicit network download"
        )
    return path


def load_tiktoken_length_counter(
    encoding_name: str = TIKTOKEN_ENCODING_NAME,
    *,
    allow_download: bool = False,
) -> TiktokenLengthCounter:
    """Load tiktoken without silently downloading encoding data.

    ``allow_download=False`` is the safe default: tiktoken must already be
    installed and the target encoding's actual cache file must exist.  A cache
    directory alone is insufficient.  Any failure is raised as
    ``TokenizerUnavailable``; callers must not fall back to character counting.
    """

    try:
        import tiktoken  # type: ignore[import-not-found]
    except ImportError as exc:
        raise TokenizerUnavailable(
            "tiktoken is not installed; token mode is blocked and must not "
            "fall back to character counting"
        ) from exc

    if not allow_download:
        verify_tiktoken_offline_cache(encoding_name)

    try:
        encoding = tiktoken.get_encoding(encoding_name)
    except Exception as exc:  # network/cache/version failures are explicit
        raise TokenizerUnavailable(
            f"failed to load tiktoken encoding {encoding_name!r}: {exc}"
        ) from exc

    tokenizer = _TiktokenAdapter(
        encoding=encoding,
        encoding_name=encoding_name,
        config={"encoding_name": encoding_name},
    )
    return TiktokenLengthCounter(
        tokenizer=tokenizer,
        encoding_name=encoding_name,
        config={"encoding_name": encoding_name},
    )


__all__ = [
    "CharacterLengthCounter",
    "LengthCounter",
    "TIKTOKEN_ENCODING_CONTRACTS",
    "TIKTOKEN_ENCODING_NAME",
    "TIKTOKEN_ENCODING_URLS",
    "TIKTOKEN_VERSION",
    "TiktokenEncodingContract",
    "TiktokenLengthCounter",
    "TokenizerAdapter",
    "load_tiktoken_length_counter",
    "tiktoken_cache_path",
    "verify_tiktoken_offline_cache",
]
