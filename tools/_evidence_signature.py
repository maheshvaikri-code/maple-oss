# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Canonical build evidence and detached verification with a trusted public key."""

from __future__ import annotations

import json
import re

from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

_SUBJECTS = {"wheel", "sdist", "license", "notice", "inventory", "enterprise"}
_INVALID = "invalid build evidence"


def message(version: str, revision: str, run: str, hashes: dict[str, str]) -> bytes:
    """Encode the fixed v1 profile from locally computed subject digests."""
    if (
        type(version) is not str
        or len(version) > 64
        or not re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", version)
        or type(revision) is not str
        or not re.fullmatch("[0-9a-f]{40}", revision)
        or type(run) is not str
        or not re.fullmatch("[A-Za-z0-9_-]{1,64}", run)
        or type(hashes) is not dict
        or len(hashes) != len(_SUBJECTS)
    ):
        raise ValueError(_INVALID)

    # Validate and serialize the same snapshot, independent of insertion order.
    subjects = hashes.copy()
    if len(subjects) != len(_SUBJECTS) or any(
        type(name) is not str
        or name not in _SUBJECTS
        or type(digest) is not str
        or not re.fullmatch("[0-9a-f]{64}", digest)
        for name, digest in subjects.items()
    ):
        raise ValueError(_INVALID)

    return json.dumps(
        {
            "profile": "maple.build-evidence/1",
            "version": version,
            "revision": revision,
            "run": run,
            "hashes": subjects,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("ascii")


def check(
    public: bytes,
    signature: bytes,
    version: str,
    revision: str,
    run: str,
    hashes: dict[str, str],
) -> None:
    """Require a raw Ed25519 signature. The caller must independently pin the key."""
    if (
        type(public) is not bytes
        or len(public) != 32
        or type(signature) is not bytes
        or len(signature) != 64
    ):
        raise ValueError(_INVALID)
    payload = message(version, revision, run, hashes)
    try:
        Ed25519PublicKey.from_public_bytes(public).verify(signature, payload)
    except (InvalidSignature, UnsupportedAlgorithm, ValueError) as exc:
        raise ValueError(_INVALID) from exc
