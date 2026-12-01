"""Stable Parser IR warning-code registry (B3-A4).

The A0 Contract v1.0.1 (section 5.2) freezes the *shape* of a warning
(``code`` / ``message`` / ``severity``) but leaves the concrete code registry
to A4/A5.  This module is that registry.

Design rules:

* The set is deliberately small and stable.  Adding a code is a contract
  change, not an implementation detail.
* Each code has exactly one natural severity.  ``severity`` is still stored on
  every warning so consumers do not need the registry to interpret it.
* No Markdown-specific codes are defined: Markdown is contract-anticipated but
  no Markdown parser exists in B3.
* Warning codes are *not* parser errors.  Parser failures keep using
  :data:`app.modules.rag.parser_contracts.PARSER_ERROR_CODES`.
"""

from __future__ import annotations

#: Every warning code a ``ParseWarning`` may carry.
WARNING_CODES: frozenset[str] = frozenset(
    {
        "PAGE_EMPTY",
        "PAGE_NO_TEXT_LAYER",
        "PAGE_PARSE_FAILED",
        "PAGE_HAS_NO_BLOCKS",
        "HEADING_CANDIDATE_ONLY",
        "CODE_CANDIDATE_ONLY",
        "TABLE_STRUCTURE_UNVERIFIED",
        "FIGURE_EVIDENCE_PARTIAL",
        "CANONICALIZATION_APPLIED",
        "TITLE_NOT_DETECTED",
        "BBOX_UNAVAILABLE",
        "LANGUAGE_NOT_DETECTED",
    }
)

#: Allowed warning severities, matching A0 section 5.2.
WARNING_SEVERITIES: frozenset[str] = frozenset({"info", "warning", "error"})

#: The canonical severity for each registered code.
WARNING_CODE_SEVERITY: dict[str, str] = {
    "PAGE_EMPTY": "warning",
    "PAGE_NO_TEXT_LAYER": "warning",
    "PAGE_PARSE_FAILED": "error",
    "PAGE_HAS_NO_BLOCKS": "info",
    "HEADING_CANDIDATE_ONLY": "info",
    "CODE_CANDIDATE_ONLY": "info",
    "TABLE_STRUCTURE_UNVERIFIED": "info",
    "FIGURE_EVIDENCE_PARTIAL": "info",
    "CANONICALIZATION_APPLIED": "info",
    "TITLE_NOT_DETECTED": "info",
    "BBOX_UNAVAILABLE": "info",
    "LANGUAGE_NOT_DETECTED": "info",
}

if set(WARNING_CODE_SEVERITY) != set(WARNING_CODES):  # pragma: no cover - import guard
    raise RuntimeError("warning code registry and severity map are out of sync")


def is_registered_warning_code(code: str) -> bool:
    """Return whether ``code`` belongs to the frozen registry."""

    return code in WARNING_CODES


def is_valid_warning_severity(severity: str) -> bool:
    """Return whether ``severity`` is one of the allowed values."""

    return severity in WARNING_SEVERITIES


def default_severity(code: str) -> str:
    """Return the natural severity for a registered code."""

    return WARNING_CODE_SEVERITY[code]
