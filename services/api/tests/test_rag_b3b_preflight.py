"""B3-B TXT Preflight pure-unit tests.

Run with ``--noconftest`` only; no database, migrations, network, or conftest.
"""

from __future__ import annotations

import hashlib

import pytest

from app.modules.rag.parser_contracts import (
    PARSER_ERROR_CODES,
    ParseWarning,
    SourceInput,
    parser_config_hash,
)
from app.modules.rag.parser_warnings import WARNING_CODES
from app.modules.rag.preflight import (
    TXT_CONFIG_KEYS,
    TXT_DEFAULT_PARSER_CONFIG,
    TXT_MEDIA_TYPE,
    PreflightResult,
    resolve_txt_parser_config,
    run_txt_preflight,
)


def _source(
    content: bytes,
    *,
    filename: str = "book.txt",
    media_type: str = "text/plain",
    source_sha256: str | None = None,
    parser_config: dict | None = None,
) -> SourceInput:
    return SourceInput(
        source_id="rsrc_preflight",
        content=content,
        source_sha256=source_sha256 or hashlib.sha256(content).hexdigest(),
        size_bytes=len(content),
        media_type=media_type,
        original_filename=filename,
        parser_config=parser_config or {},
    )


def test_valid_utf8_is_allowed_and_keeps_source_metadata() -> None:
    content = "第一章\n正文".encode("utf-8")
    result = run_txt_preflight(_source(content))

    assert isinstance(result, PreflightResult)
    assert result.allowed is True
    assert result.text == "第一章\n正文"
    assert result.encoding == "utf-8"
    assert result.source_id == "rsrc_preflight"
    assert result.source_sha256 == hashlib.sha256(content).hexdigest()
    assert result.size_bytes == len(content)
    assert result.media_type == TXT_MEDIA_TYPE
    assert result.original_filename == "book.txt"
    assert result.error_code is None
    assert result.error_message is None
    assert result.warnings == ()
    assert result.effective_parser_config == TXT_DEFAULT_PARSER_CONFIG


def test_invalid_utf8_is_a_text_encoding_error() -> None:
    result = run_txt_preflight(_source(b"abc\xff\xfe"))

    assert result.allowed is False
    assert result.text is None
    assert result.error_code == "TEXT_ENCODING_ERROR"
    assert "UTF-8" in (result.error_message or "")


def test_empty_file_is_text_empty() -> None:
    result = run_txt_preflight(_source(b""))

    assert result.allowed is False
    assert result.error_code == "TEXT_EMPTY"
    assert result.text is None


def test_whitespace_only_file_is_text_empty() -> None:
    result = run_txt_preflight(_source(b" \n\t\r\n"))

    assert result.allowed is False
    assert result.error_code == "TEXT_EMPTY"
    assert result.text is None


def test_nul_bytes_are_rejected() -> None:
    result = run_txt_preflight(_source(b"abc\x00def"))

    assert result.allowed is False
    assert result.error_code == "PARSER_UNSUPPORTED"
    assert "NUL" in (result.error_message or "")


def test_file_type_mismatch_is_rejected() -> None:
    wrong_media = run_txt_preflight(
        _source(b"hello", media_type="application/pdf")
    )
    assert wrong_media.allowed is False
    assert wrong_media.error_code == "PARSER_UNSUPPORTED"

    wrong_suffix = run_txt_preflight(
        _source(b"hello", filename="book.md")
    )
    assert wrong_suffix.allowed is False
    assert wrong_suffix.error_code == "PARSER_UNSUPPORTED"


def test_max_bytes_is_enforced_in_memory_without_reading() -> None:
    content = b"x" * 11
    exactly = run_txt_preflight(_source(content), max_bytes=11)
    assert exactly.allowed is True

    over = run_txt_preflight(_source(content), max_bytes=10)
    assert over.allowed is False
    assert over.error_code == "PARSER_UNSUPPORTED"
    assert "preflight limit" in (over.error_message or "")


def test_inconsistent_snapshot_hash_is_rejected() -> None:
    result = run_txt_preflight(
        _source(b"hello", source_sha256="0" * 64)
    )

    assert result.allowed is False
    assert result.error_code == "PARSER_UNSUPPORTED"
    assert "sha256" in (result.error_message or "")


def test_bom_and_crlf_are_normalized_with_a_registered_warning() -> None:
    content = b"\xef\xbb\xbfa\r\nb\r\n"
    result = run_txt_preflight(_source(content))

    assert result.allowed is True
    assert result.text == "a\nb\n"
    assert result.bom_removed is True
    assert result.newlines_normalized is True
    assert len(result.warnings) == 1
    warning = result.warnings[0]
    assert isinstance(warning, ParseWarning)
    assert warning.code == "CANONICALIZATION_APPLIED"
    assert warning.code in WARNING_CODES
    assert warning.severity == "info"


def test_bom_only_file_fails_empty_but_keeps_canonicalization_warning() -> None:
    result = run_txt_preflight(_source(b"\xef\xbb\xbf"))

    assert result.allowed is False
    assert result.error_code == "TEXT_EMPTY"
    assert result.text is None
    assert result.bom_removed is True
    assert result.warnings[0].code == "CANONICALIZATION_APPLIED"


def test_unsupported_parser_config_is_rejected() -> None:
    result = run_txt_preflight(
        _source(b"hello", parser_config={"encoding": "latin-1"})
    )
    assert result.allowed is False
    assert result.error_code == "PARSER_UNSUPPORTED"
    assert "encoding" in (result.error_message or "")

    result = run_txt_preflight(
        _source(b"hello", parser_config={"normalize_newlines": False})
    )
    assert result.allowed is False
    assert result.error_code == "PARSER_UNSUPPORTED"


def test_unknown_or_misspelled_parser_config_keys_are_rejected() -> None:
    for parser_config in (
        {"unknown_option": 1},
        {"encodnig": "utf-8"},
    ):
        result = run_txt_preflight(
            _source(b"hello", parser_config=parser_config)
        )
        assert result.allowed is False
        assert result.error_code == "PARSER_UNSUPPORTED"
        assert "unknown" in (result.error_message or "").lower()


def test_invalid_whitelisted_config_values_are_rejected() -> None:
    for parser_config in (
        {"normalize_newlines": "crlf"},
        {"normalize_newlines": 1},
        {"bom_policy": "preserve"},
        {"block_strategy": "line-per-block"},
    ):
        result = run_txt_preflight(
            _source(b"hello", parser_config=parser_config)
        )
        assert result.allowed is False
        assert result.error_code == "PARSER_UNSUPPORTED"


def test_effective_config_contains_only_whitelist_keys() -> None:
    result = run_txt_preflight(_source(b"hello"))

    assert result.allowed is True
    assert set(result.effective_parser_config) == TXT_CONFIG_KEYS
    assert set(result.effective_parser_config) == {
        "encoding",
        "normalize_newlines",
        "bom_policy",
        "block_strategy",
    }


def test_default_and_explicit_equivalent_configs_hash_identically() -> None:
    default = run_txt_preflight(_source(b"hello"))
    explicit = run_txt_preflight(
        _source(
            b"hello",
            parser_config={
                "encoding": " UTF_8 ",
                "normalize_newlines": True,
                "bom_policy": "strip",
                "block_strategy": "blank-line-paragraphs-v1",
            },
        )
    )

    assert default.allowed is True
    assert explicit.allowed is True
    assert default.effective_parser_config == explicit.effective_parser_config
    assert default.effective_parser_config == TXT_DEFAULT_PARSER_CONFIG
    assert parser_config_hash(default.effective_parser_config) == (
        parser_config_hash(explicit.effective_parser_config)
    )


def test_resolve_txt_parser_config_is_closed_and_normalizing() -> None:
    config, error = resolve_txt_parser_config(
        {"encoding": "utf8", "normalize_newlines": True}
    )
    assert error is None
    assert config == TXT_DEFAULT_PARSER_CONFIG
    assert set(config) == TXT_CONFIG_KEYS

    config, error = resolve_txt_parser_config({"extra": "x"})
    assert error is not None
    assert "extra" in error
    assert config == TXT_DEFAULT_PARSER_CONFIG


def test_rejected_results_use_registered_parser_error_codes() -> None:
    for content in (b"", b"\xff", b"a\x00b"):
        result = run_txt_preflight(_source(content))
        assert result.allowed is False
        assert result.error_code in PARSER_ERROR_CODES
        assert result.error_message
        assert result.text is None


def test_invalid_max_bytes_argument_is_rejected() -> None:
    with pytest.raises(ValueError, match="max_bytes"):
        run_txt_preflight(_source(b"hello"), max_bytes=-1)
    with pytest.raises(ValueError, match="max_bytes"):
        run_txt_preflight(_source(b"hello"), max_bytes=True)  # type: ignore[arg-type]
