"""RFC 8785 / JCS canonical JSON tests for durable fingerprints."""

from __future__ import annotations

import json
import math
import random
import shutil
import subprocess
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest

from app.core.canonical_json import (
    CanonicalJSONError,
    canonical_json,
    fingerprint,
    legacy_json_fingerprint,
)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, "null"),
        (True, "true"),
        (False, "false"),
        (0, "0"),
        (-1, "-1"),
        (1.0, "1"),
        (-0.0, "0"),
        (4.5, "4.5"),
        (2e-3, "0.002"),
        (1e-6, "0.000001"),
        (1e-7, "1e-7"),
        (1e20, "100000000000000000000"),
        (1e21, "1e+21"),
        ("", '""'),
        ("é", '"é"'),
        ("\u20ac", '"€"'),
        ("\u0000", '"\\u0000"'),
        ([1, "a", None], '[1,"a",null]'),
        ({"b": 2, "a": 1}, '{"a":1,"b":2}'),
    ],
)
def test_canonical_json_vectors(value, expected: str) -> None:
    assert canonical_json(value) == expected


def test_rfc8785_number_and_string_vector() -> None:
    value = {
        "numbers": [
            333333333.33333329,
            1e30,
            4.50,
            2e-3,
            0.000000000000000000000000001,
        ],
        "string": "€$\u000f\nA'B\"\\\\\"/",
        "literals": [None, True, False],
    }
    assert canonical_json(value) == (
        '{"literals":[null,true,false],'
        '"numbers":[333333333.3333333,1e+30,4.5,0.002,1e-27],'
        '"string":"€$\\u000f\\nA\'B\\"\\\\\\\\\\"/"}'
    )


def test_arrays_preserve_order_and_objects_sort_keys() -> None:
    assert canonical_json(["first", "second"]) == '["first","second"]'
    assert canonical_json({"z": 1, "a": 2}) == '{"a":2,"z":1}'
    assert canonical_json({"outer": {"z": 1, "a": 2}}) == '{"outer":{"a":2,"z":1}}'


def test_utf16_key_ordering() -> None:
    # U+FFFF sorts before U+1F600 by UTF-16 code units, unlike code-point order.
    value = {"\U0001F600": "astral", "\uffff": "bmp"}
    assert canonical_json(value) == '{"😀":"astral","￿":"bmp"}'


def test_unicode_is_not_normalized() -> None:
    composed = "é"
    decomposed = "e\u0301"
    assert composed != decomposed
    assert canonical_json(composed) != canonical_json(decomposed)


def test_accepts_only_ieee754_safe_integers() -> None:
    assert canonical_json((2**53) - 1) == str((2**53) - 1)
    assert canonical_json(-(2**53) + 1) == str(-(2**53) + 1)
    assert canonical_json(True) == "true"
    assert canonical_json(False) == "false"

    for value in (2**53, -(2**53), 10**30, -(10**30)):
        with pytest.raises(CanonicalJSONError, match="safe integer"):
            canonical_json(value)


def test_finite_float_is_not_treated_as_large_integer() -> None:
    # 1e20 is a legal binary64 value even though it is numerically far above
    # the safe-integer range.  Only Python int inputs are constrained.
    assert canonical_json(1e20) == "100000000000000000000"
    assert canonical_json(1.0) == "1"
    assert canonical_json(-0.0) == "0"


def test_rejects_nan_and_infinity() -> None:
    for value in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(CanonicalJSONError):
            canonical_json(value)


@pytest.mark.parametrize(
    "value",
    [
        (1, 2),
        {1, 2},
        b"bytes",
        Decimal("1.2"),
        datetime(2026, 11, 30, tzinfo=timezone.utc),
        Path("tmp/file"),
        uuid4(),
    ],
)
def test_rejects_non_json_types(value) -> None:
    with pytest.raises(CanonicalJSONError):
        canonical_json(value)


def test_rejects_non_string_keys_and_lone_surrogates() -> None:
    with pytest.raises(CanonicalJSONError):
        canonical_json({1: "not a JSON object"})
    with pytest.raises(CanonicalJSONError):
        canonical_json("\ud800")


def test_legacy_and_jcs_hashes_agree_for_current_callers() -> None:
    payloads = [
        {"kind": "dossier_rollup"},
        {"kind": "test", "payload": {}},
        {"stage": "test_stage", "key": "key"},
        {
            "run_kind": "dossier_rollup",
            "pipeline": "dossier",
            "stage": "dossier_rollup",
            "scope_type": "rag_dossier",
            "scope_id": "rdos_test",
            "params": {},
        },
        {"kind": "fixture"},
    ]
    for payload in payloads:
        assert legacy_json_fingerprint(payload) == fingerprint(payload)


def test_legacy_and_jcs_hashes_differ_for_out_of_scope_values() -> None:
    # These are the historical compatibility boundaries; they are fixed here
    # rather than silently changing persisted hash semantics.
    assert legacy_json_fingerprint(1.0) != fingerprint(1.0)
    assert legacy_json_fingerprint(1e-7) != fingerprint(1e-7)
    astral = {"\U0001F600": 1, "\uffff": 2}
    assert legacy_json_fingerprint(astral) != fingerprint(astral)


def test_legacy_json_accepts_what_jcs_rejects() -> None:
    # The old Python serializer accepted these values; the new canonicalizer
    # intentionally rejects them.  This is why the legacy path is explicit.
    assert legacy_json_fingerprint((1, 2))
    assert legacy_json_fingerprint(float("nan"))
    assert legacy_json_fingerprint(float("inf"))
    with pytest.raises(CanonicalJSONError):
        canonical_json((1, 2))
    with pytest.raises(CanonicalJSONError):
        canonical_json(float("nan"))
    with pytest.raises(CanonicalJSONError):
        canonical_json(float("inf"))


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is not installed")
def test_finite_double_serialization_matches_ecmascript_node() -> None:
    rng = random.Random(8785)
    values: list[float] = []
    while len(values) < 512:
        value = rng.uniform(-1e6, 1e6)
        if rng.random() < 0.5:
            value = math.ldexp(rng.uniform(-1, 1), rng.randint(-1000, 1000))
        if math.isfinite(value):
            values.append(value)
    values.extend([1e-6, 1e-7, 1e20, 1e21, 1e-27, 1e30, -0.0])

    script = (
        'const fs=require("fs");'
        'const values=JSON.parse(fs.readFileSync(0,"utf8"));'
        'console.log(JSON.stringify(values.map((value)=>JSON.stringify(value))));'
    )
    completed = subprocess.run(
        ["node", "-e", script],
        input=json.dumps(values),
        text=True,
        capture_output=True,
        check=True,
    )
    expected = json.loads(completed.stdout)
    assert [canonical_json(value) for value in values] == expected


def test_fingerprint_is_sha256_of_canonical_utf8() -> None:
    value = {"b": 2, "a": 1}
    digest = fingerprint(value)
    assert len(digest) == 64
    assert int(digest, 16) >= 0
    assert digest == "43258cff783fe7036d8a43033f830adfc60ec037382473548ac742b888292777"


def test_legacy_simple_payload_hashes_remain_stable() -> None:
    # Existing Dossier idempotency payloads use only this simple shape.
    assert fingerprint({"kind": "dossier_rollup"}) == (
        "2f6f0cb36e880ee7460d1c03ae41ec7bc913bb753c76bed777628a80a11d2f35"
    )
