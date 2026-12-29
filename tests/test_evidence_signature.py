# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Detached evidence signatures must bind exactly the expected build context."""

from __future__ import annotations

from typing import Any

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from tools._evidence_signature import check, message

_VERSION = "2.2.0"
_REVISION = "12ab" * 10
_RUN = "job_42-1"
_HASHES = {
    "wheel": "a" * 64,
    "sdist": "b" * 64,
    "license": "c" * 64,
    "notice": "d" * 64,
    "inventory": "e" * 64,
    "enterprise": "f" * 64,
}
_CONTEXT = (_VERSION, _REVISION, _RUN, _HASHES)


class _String(str):
    pass


@pytest.fixture
def signed() -> tuple[bytes, bytes]:
    private = Ed25519PrivateKey.generate()
    return private.public_key().public_bytes_raw(), private.sign(message(*_CONTEXT))


@pytest.mark.parametrize(
    "field,value",
    [
        ("version", "1.0"),
        ("version", "1.0.0.0"),
        ("version", "1.01.0"),
        ("version", "١.0.0"),
        ("version", "1" * 61 + ".0.0"),
        ("version", 1),
        ("revision", "1" * 39),
        ("revision", "a" * 41),
        ("revision", _REVISION.upper()),
        ("revision", _REVISION + "\n"),
        ("revision", _String(_REVISION)),
        ("run", ""),
        ("run", "X" * 65),
        ("run", "job:42"),
        ("run", "job１"),
        ("run", True),
        ("hashes", None),
        ("hashes", dict(_HASHES, extra="a" * 64)),
        ("hashes", dict(list(_HASHES.items())[1:])),
        ("hashes", dict(list(_HASHES.items())[1:], whl="a" * 64)),
        ("hashes", {_String(k): v for k, v in _HASHES.items()}),
        ("hashes", dict(_HASHES, wheel="A" * 64)),
        ("hashes", dict(_HASHES, sdist="0" * 63)),
        ("hashes", dict(_HASHES, inventory="0" * 65)),
        ("hashes", dict(_HASHES, notice=b"1" * 64)),
        ("hashes", dict(_HASHES, license=_String("c" * 64))),
        ("hashes", dict(_HASHES, enterprise="g" * 64)),
    ],
)
def test_invalid_evidence(field: str, value: Any) -> None:
    fields: dict[str, Any] = dict(
        zip(("version", "revision", "run", "hashes"), _CONTEXT)
    )
    fields[field] = value
    with pytest.raises(ValueError, match="^invalid build evidence$"):
        message(**fields)


def test_profile_and_canonical_bytes(signed: tuple[bytes, bytes]) -> None:
    expected = (
        '{"hashes":{"enterprise":"'
        + "f" * 64
        + '","inventory":"'
        + "e" * 64
        + '","license":"'
        + "c" * 64
        + '","notice":"'
        + "d" * 64
        + '","sdist":"'
        + "b" * 64
        + '","wheel":"'
        + "a" * 64
        + '"},"profile":"maple.build-evidence/1","revision":"'
        + _REVISION
        + '","run":"job_42-1","version":"2.2.0"}'
    )
    assert message(*_CONTEXT) == expected.encode("ascii")
    reordered = dict(reversed(_HASHES.items()))
    check(*signed, _VERSION, _REVISION, _RUN, reordered)


@pytest.mark.parametrize("run", ["a", "A0-_" * 16])
def test_valid_context_boundaries(run: str) -> None:
    version = "1" * 60 + ".0.0"
    private = Ed25519PrivateKey.generate()
    args = (version, _REVISION, run, _HASHES)
    check(private.public_key().public_bytes_raw(), private.sign(message(*args)), *args)


@pytest.mark.parametrize("subject", list(_HASHES))
def test_substitution_rejected(signed: tuple[bytes, bytes], subject: str) -> None:
    changed = {**_HASHES, subject: "0" * 64}
    with pytest.raises(ValueError, match="^invalid build evidence$"):
        check(*signed, _VERSION, _REVISION, _RUN, changed)


def test_wrong_context_or_trust_anchor(signed: tuple[bytes, bytes]) -> None:
    public, signature = signed
    other = Ed25519PrivateKey.generate().public_key().public_bytes_raw()
    for args in [
        (other, signature, _VERSION, _REVISION, _RUN),
        (public, signature, "2.2.1", _REVISION, _RUN),
        (public, signature, _VERSION, "0" * 40, _RUN),
        (public, signature, _VERSION, _REVISION, "job_42-2"),
    ]:
        with pytest.raises(ValueError, match="^invalid build evidence$"):
            check(*args, _HASHES)


def test_malformed_or_altered_receipt(signed: tuple[bytes, bytes]) -> None:
    public, signature = signed
    changed = bytes([signature[0] ^ 1]) + signature[1:]
    malformed: list[tuple[Any, Any]] = [
        (bytearray(public), signature),
        (public[:-1], signature),
        (public + b"x", signature),
        (public, memoryview(signature)),
        (public, signature[:-1]),
        (public, signature + b"x"),
        (public, changed),
    ]
    for key, receipt in malformed:
        with pytest.raises(ValueError, match="^invalid build evidence$"):
            check(key, receipt, *_CONTEXT)
