"""B3-B TXT Preflight / Quality Gate.

The preflight consumes an already-verified ``SourceInput`` (normally built from
the A3 ``VerifiedSourceSnapshot``).  It never opens, stats, hashes or re-reads
the source file: A3 already did that, and this module must not create a second
mutable-path read.

The result is an explicit contract for the next Parser:

* ``allowed`` tells the caller whether a Canonical Document may be produced;
* failures carry a stable ``PARSER_ERROR_CODES`` code and a message;
* success carries the decoded/normalized text and the effective parser config;
* warnings use the frozen A4 ``ParseWarning`` registry.

TXT canonicalization for the first parser is deliberately small and explicit:

* strict UTF-8 decoding (no replacement characters);
* one leading UTF-8 BOM is stripped;
* CRLF and lone CR are normalized to LF;
* files with no non-whitespace text are rejected as ``TEXT_EMPTY``;
* NUL bytes are rejected as unsupported TXT content.

The canonical text is always the normalized text returned here.  Source-level
SHA256/size still describe the original raw bytes.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from app.modules.rag.parser_contracts import (
    PARSER_ERROR_CODES,
    ParseWarning,
    SourceInput,
)

TXT_MEDIA_TYPE = "text/plain"
TXT_SUFFIX = ".txt"

TXT_DEFAULT_PARSER_CONFIG: dict[str, Any] = {
    "encoding": "utf-8",
    "normalize_newlines": "lf",
    "bom_policy": "strip",
    "block_strategy": "blank-line-paragraphs-v1",
}

TXT_CONFIG_KEYS: frozenset[str] = frozenset(TXT_DEFAULT_PARSER_CONFIG)

_UTF8_BOM = b"\xef\xbb\xbf"


@dataclass(frozen=True, slots=True)
class PreflightResult:
    """Result of the TXT preflight.

    ``allowed=True`` requires ``text`` and forbids errors.
    ``allowed=False`` forbids ``text`` and requires an error code/message.
    Warnings may be present on either path (for example a canonicalization
    warning recorded before an empty-text rejection).
    """

    allowed: bool
    source_id: str
    source_sha256: str
    size_bytes: int
    media_type: str
    original_filename: str
    effective_parser_config: Mapping[str, Any]
    warnings: tuple[ParseWarning, ...] = ()
    text: str | None = None
    encoding: str | None = None
    bom_removed: bool = False
    newlines_normalized: bool = False
    error_code: str | None = None
    error_message: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.allowed, bool):
            raise ValueError("allowed must be a bool")
        if self.allowed:
            if not isinstance(self.text, str):
                raise ValueError("allowed preflight must carry text")
            if not self.encoding:
                raise ValueError("allowed preflight must carry an encoding")
            if self.error_code is not None or self.error_message is not None:
                raise ValueError("allowed preflight must not carry an error")
        else:
            if self.text is not None:
                raise ValueError("rejected preflight must not carry text")
            if (
                not isinstance(self.error_code, str)
                or self.error_code not in PARSER_ERROR_CODES
            ):
                raise ValueError(
                    f"rejected preflight must use a registered parser error code, "
                    f"got {self.error_code!r}"
                )
            if not isinstance(self.error_message, str) or not self.error_message:
                raise ValueError("rejected preflight must carry an error message")
        if not isinstance(self.warnings, tuple):
            raise ValueError("warnings must be a tuple")
        for index, warning in enumerate(self.warnings):
            if not isinstance(warning, ParseWarning):
                raise ValueError(f"warnings[{index}] must be a ParseWarning")
        if not isinstance(self.effective_parser_config, Mapping):
            raise ValueError("effective_parser_config must be a mapping")
        if set(self.effective_parser_config) != TXT_CONFIG_KEYS:
            raise ValueError(
                "effective_parser_config must contain exactly the TXT "
                f"whitelist keys {sorted(TXT_CONFIG_KEYS)}"
            )
        if not isinstance(self.bom_removed, bool):
            raise ValueError("bom_removed must be a bool")
        if not isinstance(self.newlines_normalized, bool):
            raise ValueError("newlines_normalized must be a bool")


def _normalized_media_type(media_type: str) -> str:
    return media_type.split(";", 1)[0].strip().lower()


def resolve_txt_parser_config(
    parser_config: Mapping[str, Any],
) -> tuple[dict[str, Any], str | None]:
    """Return the effective TXT config, or an error for unsupported knobs.

    The effective config contains only the four whitelisted keys.  Unknown
    keys (including misspellings) are rejected rather than silently hashed.
    """

    unknown = sorted(set(parser_config) - TXT_CONFIG_KEYS)
    if unknown:
        return dict(TXT_DEFAULT_PARSER_CONFIG), (
            "unknown TXT parser_config key(s): " + ", ".join(unknown)
        )

    config = dict(TXT_DEFAULT_PARSER_CONFIG)
    config.update(dict(parser_config))

    encoding = config["encoding"]
    if not isinstance(encoding, str):
        return config, "parser_config.encoding must be a string"
    normalized_encoding = encoding.strip().lower().replace("_", "-")
    if normalized_encoding not in {"utf-8", "utf8"}:
        return config, f"unsupported TXT encoding: {encoding!r}"
    config["encoding"] = "utf-8"

    normalize_newlines = config["normalize_newlines"]
    if not (
        (isinstance(normalize_newlines, bool) and normalize_newlines is True)
        or (isinstance(normalize_newlines, str) and normalize_newlines == "lf")
    ):
        return config, "parser_config.normalize_newlines must be 'lf' or true"
    config["normalize_newlines"] = "lf"

    bom_policy = config["bom_policy"]
    if not (isinstance(bom_policy, str) and bom_policy == "strip"):
        return config, "parser_config.bom_policy must be 'strip'"
    config["bom_policy"] = "strip"

    block_strategy = config["block_strategy"]
    if not (
        isinstance(block_strategy, str)
        and block_strategy == "blank-line-paragraphs-v1"
    ):
        return config, (
            "parser_config.block_strategy must be "
            "'blank-line-paragraphs-v1'"
        )
    config["block_strategy"] = "blank-line-paragraphs-v1"
    return config, None


def _failure(
    source: SourceInput,
    config: Mapping[str, Any],
    code: str,
    message: str,
    *,
    warnings: tuple[ParseWarning, ...] = (),
    bom_removed: bool = False,
    newlines_normalized: bool = False,
) -> PreflightResult:
    return PreflightResult(
        allowed=False,
        source_id=source.source_id,
        source_sha256=source.source_sha256,
        size_bytes=source.size_bytes,
        media_type=source.media_type,
        original_filename=source.original_filename,
        effective_parser_config=config,
        warnings=warnings,
        text=None,
        encoding=None,
        bom_removed=bom_removed,
        newlines_normalized=newlines_normalized,
        error_code=code,
        error_message=message,
    )


def run_txt_preflight(
    source: SourceInput,
    *,
    max_bytes: int | None = None,
) -> PreflightResult:
    """Validate one verified TXT SourceInput without reading the source file.

    ``max_bytes`` is an optional in-memory guard for callers that have not
    already enforced the A3 read limit.  The production runtime consumes an A3
    snapshot, so this function never opens the path or performs a second read.
    """

    if max_bytes is not None:
        if (
            isinstance(max_bytes, bool)
            or not isinstance(max_bytes, int)
            or max_bytes < 0
        ):
            raise ValueError("max_bytes must be None or a non-negative int")

    config, config_error = resolve_txt_parser_config(source.parser_config)
    if config_error is not None:
        return _failure(source, config, "PARSER_UNSUPPORTED", config_error)

    if max_bytes is not None and len(source.content) > max_bytes:
        return _failure(
            source,
            config,
            "PARSER_UNSUPPORTED",
            f"source exceeds the {max_bytes} byte preflight limit",
        )

    if _normalized_media_type(source.media_type) != TXT_MEDIA_TYPE:
        return _failure(
            source,
            config,
            "PARSER_UNSUPPORTED",
            f"unsupported TXT media type: {source.media_type!r}",
        )

    if Path(source.original_filename).suffix.lower() != TXT_SUFFIX:
        return _failure(
            source,
            config,
            "PARSER_UNSUPPORTED",
            f"unsupported TXT filename suffix: {source.original_filename!r}",
        )

    actual_sha256 = hashlib.sha256(source.content).hexdigest()
    if actual_sha256 != source.source_sha256:
        return _failure(
            source,
            config,
            "PARSER_UNSUPPORTED",
            "source snapshot sha256 does not match content",
        )

    had_bom = source.content.startswith(_UTF8_BOM)
    try:
        decoded = source.content.decode(
            "utf-8-sig" if had_bom else "utf-8", errors="strict"
        )
    except UnicodeDecodeError as exc:
        return _failure(
            source,
            config,
            "TEXT_ENCODING_ERROR",
            f"TXT is not valid UTF-8: {exc}",
        )

    if "\x00" in decoded:
        return _failure(
            source,
            config,
            "PARSER_UNSUPPORTED",
            "TXT contains NUL bytes",
        )

    normalized = decoded.replace("\r\n", "\n").replace("\r", "\n")
    changes: list[str] = []
    if had_bom:
        changes.append("UTF-8 BOM removed")
    if normalized != decoded:
        changes.append("CRLF/CR normalized to LF")
    warnings: tuple[ParseWarning, ...] = ()
    if changes:
        warnings = (
            ParseWarning.for_code(
                "CANONICALIZATION_APPLIED", "; ".join(changes)
            ),
        )

    if not normalized.strip():
        return _failure(
            source,
            config,
            "TEXT_EMPTY",
            "TXT contains no non-whitespace text",
            warnings=warnings,
            bom_removed=had_bom,
            newlines_normalized=normalized != decoded,
        )

    return PreflightResult(
        allowed=True,
        source_id=source.source_id,
        source_sha256=source.source_sha256,
        size_bytes=source.size_bytes,
        media_type=source.media_type,
        original_filename=source.original_filename,
        effective_parser_config=config,
        warnings=warnings,
        text=normalized,
        encoding="utf-8",
        bom_removed=had_bom,
        newlines_normalized=normalized != decoded,
    )


__all__ = [
    "PreflightResult",
    "TXT_CONFIG_KEYS",
    "TXT_DEFAULT_PARSER_CONFIG",
    "TXT_MEDIA_TYPE",
    "TXT_SUFFIX",
    "resolve_txt_parser_config",
    "run_txt_preflight",
]
