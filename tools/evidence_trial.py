# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Offline rehearsal. Only ephemeral test keys are used in this process."""

from __future__ import annotations

import subprocess
import sys

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from maple import __version__
from tools._evidence_signature import message
from tools.verify_evidence import _FAILED, _VERIFIED, collect


def _verify(
    revision: str, run: str, public: bytes, signature: bytes, *, accept: bool
) -> None:
    child = subprocess.run(
        [
            sys.executable,
            "-B",
            "-m",
            "tools.verify_evidence",
            revision,
            run,
            public.hex(),
        ],
        input=signature.hex().encode(),
        capture_output=True,
        timeout=60,
        env={},
    )
    expected = (0, _VERIFIED, b"") if accept else (1, b"", _FAILED)
    if (child.returncode, child.stdout, child.stderr) != expected:
        raise ValueError("unexpected verification result")


def main() -> int:
    try:
        revision, run = sys.argv[1:]
        data = message(__version__, revision, run, collect())
        key = Ed25519PrivateKey.generate()
        public = key.public_key().public_bytes_raw()
        signature = key.sign(data)
        del key
        wrong_run = "other" if run != "other" else "different"
        changed = bytes([signature[0] ^ 1]) + signature[1:]
        other = Ed25519PrivateKey.generate().public_key().public_bytes_raw()
        _verify(revision, run, public, signature, accept=True)
        _verify(revision, wrong_run, public, signature, accept=False)
        _verify(revision, run, public, changed, accept=False)
        _verify(revision, run, other, signature, accept=False)
        # End with a valid control so persistent input loss cannot pass the drill.
        _verify(revision, run, public, signature, accept=True)
        sys.stdout.buffer.write(
            b'{"negative_checks":3,"release_ready":false,"verified":true}\n'
        )
    except Exception:
        sys.stderr.buffer.write(b"Evidence trial failed\n")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
