"""Strict RFC 8785 (JCS) canonical JSON for durable fingerprints.

The helper is intentionally small and dependency-free.  It accepts only the
JSON data model and rejects values that Python's permissive ``json`` module
would otherwise serialize in an implementation-defined way (notably NaN,
Infinity, tuples, bytes and arbitrary objects).
"""

from __future__ import annotations

import hashlib
import json
import math
from typing import Any


class CanonicalJSONError(ValueError):
    """Raised when a value is not valid JSON for canonical fingerprinting."""


_MAX_SAFE_INTEGER = (2**53) - 1
_MIN_SAFE_INTEGER = -_MAX_SAFE_INTEGER


_ESCAPES = {
    '"': '\\"',
    "\\": "\\\\",
    "\b": "\\b",
    "\f": "\\f",
    "\n": "\\n",
    "\r": "\\r",
    "\t": "\\t",
}


def _is_surrogate(value: int) -> bool:
    return 0xD800 <= value <= 0xDFFF


def _check_string(value: str) -> None:
    for char in value:
        codepoint = ord(char)
        if _is_surrogate(codepoint):
            raise CanonicalJSONError("lone surrogate is not valid Unicode")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as exc:  # pragma: no cover - guarded above
        raise CanonicalJSONError("string is not valid UTF-8") from exc


def _quote(value: str) -> str:
    _check_string(value)
    parts: list[str] = ['"']
    for char in value:
        escaped = _ESCAPES.get(char)
        if escaped is not None:
            parts.append(escaped)
        elif ord(char) < 0x20:
            parts.append(f"\\u{ord(char):04x}")
        else:
            parts.append(char)
    parts.append('"')
    return "".join(parts)


def _sort_key(value: str) -> bytes:
    # JCS sorts object keys by UTF-16 code units.  UTF-16BE bytes preserve that
    # ordering for well-formed Unicode without requiring a UTF-16 Python build.
    _check_string(value)
    return value.encode("utf-16-be")


def _float_to_jcs(value: float) -> str:
    """Render a finite IEEE-754 double using ECMAScript Number::toString."""
    if value == 0:
        return "0"
    if value < 0:
        return "-" + _float_to_jcs(-value)

    text = repr(value)
    if "e" in text or "E" in text:
        mantissa, exponent_text = text.lower().split("e", 1)
        exponent = int(exponent_text)
    else:
        mantissa = text
        exponent = 0

    if "." in mantissa:
        integer_part, fraction_part = mantissa.split(".", 1)
    else:
        integer_part, fraction_part = mantissa, ""

    digits = (integer_part + fraction_part).lstrip("0")
    if not digits:
        return "0"

    # value == int(digits) * 10 ** decimal_exp
    decimal_exp = exponent - len(fraction_part)

    # Normalize trailing zeros from the shortest representation.
    stripped = digits.rstrip("0")
    decimal_exp += len(digits) - len(stripped)
    digits = stripped or "0"

    scientific_exp = len(digits) - 1 + decimal_exp

    if -6 <= scientific_exp < 21:
        decimal_pos = scientific_exp + 1
        if decimal_pos <= 0:
            return "0." + ("0" * (-decimal_pos)) + digits
        if decimal_pos >= len(digits):
            return digits + ("0" * (decimal_pos - len(digits)))
        return digits[:decimal_pos] + "." + digits[decimal_pos:]

    mantissa_digits = digits[0]
    if len(digits) > 1:
        mantissa_digits += "." + digits[1:]
    sign = "+" if scientific_exp >= 0 else "-"
    return f"{mantissa_digits}e{sign}{abs(scientific_exp)}"


def _serialize(value: Any) -> str:
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, str):
        return _quote(value)
    if isinstance(value, int):
        if value > _MAX_SAFE_INTEGER or value < _MIN_SAFE_INTEGER:
            raise CanonicalJSONError(
                "integer outside IEEE 754 safe integer range: "
                f"{value}"
            )
        return str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise CanonicalJSONError("NaN and Infinity are not valid JSON numbers")
        return _float_to_jcs(value)
    if isinstance(value, list):
        return "[" + ",".join(_serialize(item) for item in value) + "]"
    if isinstance(value, dict):
        items: list[tuple[str, Any]] = []
        for key, item in value.items():
            if not isinstance(key, str):
                raise CanonicalJSONError("object keys must be strings")
            items.append((key, item))
        items.sort(key=lambda item: _sort_key(item[0]))
        return "{" + ",".join(
            f"{_quote(key)}:{_serialize(item)}" for key, item in items
        ) + "}"
    raise CanonicalJSONError(
        f"unsupported type for canonical JSON: {type(value).__name__}"
    )


def canonical_json(value: Any) -> str:
    """Return the RFC 8785/JCS UTF-8 JSON text for ``value``.

    The current implementation covers the JSON data model required by the
    Workbench fingerprints.  It deliberately does not fall back to ``repr`` or
    ``str`` for unsupported Python values.
    """
    return _serialize(value)


def fingerprint(value: Any) -> str:
    """Return a lowercase SHA-256 hex digest of canonical UTF-8 JSON."""
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def legacy_json_fingerprint(value: Any) -> str:
    """Preserve the pre-JCS Python ``json.dumps`` hash for legacy fields.

    This is intentionally not canonical JSON.  It exists only for existing,
    unversioned persisted fields (``execution_runs``/``rag_document_sets``/
    ``execution_runs.config_hash``) whose historical values were produced by
    the old serializer.  New fingerprints must use :func:`fingerprint`.
    """
    canonical = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
