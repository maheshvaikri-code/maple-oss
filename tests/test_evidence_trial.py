# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Exercise build evidence composition and process boundaries without real keys."""

from __future__ import annotations

import io
import json
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from maple import __version__
from tools import evidence_trial as trial
from tools import verify_evidence as verifier
from tools._evidence_signature import message

_REV = "ab" * 20
_RUN = "other"
_OK = b'{"release_ready":false,"verified":true}\n'
_DENIED = b"Evidence verification failed\n"
_TRIAL_OK = b'{"negative_checks":3,"release_ready":false,"verified":true}\n'
_TRIAL_FAILED = b"Evidence trial failed\n"
_ARCHIVES = {
    k: value * 64 for k, value in zip(("wheel", "sdist", "license", "notice"), "1234")
}
_HASHES = dict(_ARCHIVES, inventory="5" * 64, enterprise="6" * 64)


def test_collect_matches_existing_producers(monkeypatch: pytest.MonkeyPatch) -> None:
    root = Path(__file__).resolve().parents[1]
    monkeypatch.chdir(root)

    def sample(path: Path, version: str) -> dict[str, str]:
        assert (path, version) == (root, __version__)
        return _ARCHIVES.copy()

    monkeypatch.setattr(verifier, "subjects", sample)
    data = subprocess.check_output(
        [sys.executable, "-m", "tools.lock_inventory"], timeout=30
    )
    inventory = json.dumps(
        json.loads(data), sort_keys=True, separators=(",", ":")
    ).encode()
    assert verifier.collect() == dict(
        _ARCHIVES,
        inventory=sha256(inventory).hexdigest(),
        enterprise=verifier.exercise()["manifest_sha256"],
    )


@pytest.mark.parametrize("scenario", ["missing", "mismatch", "inventory", "manifest"])
def test_collect_requires_all_inputs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    scenario: str,
    capsysbinary: pytest.CaptureFixture[bytes],
) -> None:
    monkeypatch.chdir(tmp_path)
    if scenario != "missing":
        (tmp_path / "VERSION").write_text(
            "0.0.0" if scenario == "mismatch" else __version__
        )
    monkeypatch.setattr(verifier, "subjects", lambda *args: _ARCHIVES.copy())
    monkeypatch.setattr(
        verifier,
        "exercise",
        lambda: dict(manifest_sha256=None if scenario == "manifest" else "6" * 64),
    )
    monkeypatch.setattr(sys, "argv", ["trial", _REV, _RUN])
    assert trial.main() == 1
    assert capsysbinary.readouterr() == (b"", _TRIAL_FAILED)


@pytest.mark.parametrize(
    "fault",
    [
        "none",
        "hex",
        "extra",
        "short",
        "invalid",
        "key",
        "revision",
        "run",
        "artifact",
        "missing",
    ],
)
def test_detached_cli(
    fault: str,
    monkeypatch: pytest.MonkeyPatch,
    capsysbinary: pytest.CaptureFixture[bytes],
) -> None:
    key = Ed25519PrivateKey.generate()
    pin = key.public_key().public_bytes_raw().hex()
    raw = key.sign(message(__version__, _REV, _RUN, _HASHES)).hex().encode()
    args = ["verify", _REV, _RUN, pin]
    hashes = _HASHES.copy()
    if fault == "hex":
        raw = b"A" * 128
    elif fault == "extra":
        raw += b"\n"
    elif fault == "short":
        raw = raw[:-1]
    elif fault == "invalid":
        raw = b"!" * 128
    elif fault == "key":
        args[-1] = "B" * 64
    elif fault == "revision":
        args[1] = "f" * 40
    elif fault == "run":
        args[2] = "another"
    elif fault == "artifact":
        hashes["wheel"] = "f" * 64
    elif fault == "missing":
        args.pop()
    monkeypatch.setattr(verifier, "collect", lambda: hashes)
    monkeypatch.setattr(sys, "argv", args)
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(raw)))
    if fault == "none":
        assert verifier.main() == 0
        assert capsysbinary.readouterr() == (_OK, b"")
    else:
        assert verifier.main() == 1
        assert capsysbinary.readouterr() == (b"", _DENIED)


@pytest.mark.parametrize(
    "fault",
    ["none", "timeout", "stderr", "stdout", "accept", "reject", "crash", "lost"],
)
def test_process_controls(
    fault: str,
    monkeypatch: pytest.MonkeyPatch,
    capsysbinary: pytest.CaptureFixture[bytes],
) -> None:
    requests: list[tuple[str, str, bytes]] = []

    def child(command: list[str], **options: Any) -> subprocess.CompletedProcess[bytes]:
        assert command[:5] == [
            sys.executable,
            "-B",
            "-m",
            "tools.verify_evidence",
            _REV,
        ]
        run, pin = command[5:]
        raw = options.pop("input")
        assert options == dict(capture_output=True, timeout=60, env={})
        requests.append((run, pin, raw))
        try:
            Ed25519PublicKey.from_public_bytes(bytes.fromhex(pin)).verify(
                bytes.fromhex(raw.decode()), message(__version__, _REV, run, _HASHES)
            )
            good = True
        except InvalidSignature:
            good = False
        if fault == "timeout":
            raise subprocess.TimeoutExpired("sensitive", 60)
        if fault == "lost" and len(requests) == 5:
            good = False
        if fault == "accept" or fault == "reject":
            good = fault == "accept"
        code, out, err = (0, _OK, b"") if good else (1, b"", _DENIED)
        if fault == "stderr" and good:
            err = b"sensitive"
        if fault == "stdout" and not good:
            out = b"sensitive"
        if fault == "crash" and not good:
            code = 2
        return subprocess.CompletedProcess(command, code, out, err)

    monkeypatch.setattr(sys, "argv", ["trial", _REV, _RUN])
    monkeypatch.setattr(trial, "collect", lambda: _HASHES.copy())
    monkeypatch.setattr(subprocess, "run", child)
    if fault == "none":
        assert trial.main() == 0
        assert capsysbinary.readouterr() == (_TRIAL_OK, b"")
        first, context, changed, other, last = requests
        run, pin, raw = first
        assert first == last and run == _RUN
        assert context[0] != run and context[1:] == (pin, raw)
        assert changed[:2] == (run, pin) and changed[2] != raw
        assert other[0] == run and other[1] != pin and other[2] == raw
    else:
        assert trial.main() == 1
        assert capsysbinary.readouterr() == (b"", _TRIAL_FAILED)
