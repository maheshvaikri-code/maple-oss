# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""The signing handoff must be byte exact and fail closed."""

import sys

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from maple import __version__
from tools import evidence_statement
from tools._evidence_signature import check

REV = "a" * 40
HASHES = dict.fromkeys(
    "wheel sdist license notice inventory enterprise".split(), "b" * 64
)


def test_detached_handoff(
    monkeypatch: pytest.MonkeyPatch, capsysbinary: pytest.CaptureFixture[bytes]
) -> None:
    monkeypatch.setattr(sys, "argv", ["export", REV, "run"])
    monkeypatch.setattr(evidence_statement, "collect", lambda: HASHES)
    assert evidence_statement.main() == 0
    data, err = capsysbinary.readouterr()
    assert not err and data.endswith(b"}")
    key = Ed25519PrivateKey.generate()
    check(
        key.public_key().public_bytes_raw(),
        key.sign(data),
        __version__,
        REV,
        "run",
        HASHES,
    )


@pytest.mark.parametrize(
    "args", [[], ["bad", "run"], [REV, "invalid run"], [REV, "run"]]
)
def test_no_partial_statement(
    monkeypatch: pytest.MonkeyPatch,
    capsysbinary: pytest.CaptureFixture[bytes],
    args: list[str],
) -> None:
    def collect() -> dict[str, str]:
        if args == [REV, "run"]:
            raise ValueError("confidential input")
        return HASHES

    monkeypatch.setattr(sys, "argv", ["export", *args])
    monkeypatch.setattr(evidence_statement, "collect", collect)
    assert evidence_statement.main() == 1
    assert capsysbinary.readouterr() == (b"", b"Evidence statement failed\n")
