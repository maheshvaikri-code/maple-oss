# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Rebuild local evidence and verify a detached signature against a trusted pin."""

from __future__ import annotations

import io
import json
import re
import sys
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from pathlib import Path

from maple import __version__
from tools import lock_inventory
from tools._build_subjects import subjects
from tools._enterprise_delivery import exercise
from tools._evidence_signature import check

_VERIFIED = b'{"release_ready":false,"verified":true}\n'
_FAILED = b"Evidence verification failed\n"


def _inventory_digest() -> str:
    # CLI-only. Reuse the inventory producer and keep its diagnostics private.
    with redirect_stdout(io.StringIO()) as output, redirect_stderr(
        io.StringIO()
    ) as err:
        if lock_inventory.main() != 0 or err.tell():
            raise ValueError("inventory unavailable")
    inventory = lock_inventory.parse(output.getvalue().encode())
    canonical = json.dumps(inventory, sort_keys=True, separators=(",", ":")).encode()
    return sha256(canonical).hexdigest()


def collect() -> dict[str, str]:
    """Collect in a stable trusted checkout using the current installation mode."""
    version = __version__.encode("ascii")
    if lock_inventory.read(Path("VERSION")) not in (
        version,
        version + b"\n",
        version + b"\r\n",
    ):
        raise ValueError("version mismatch")
    hashes = subjects(Path.cwd(), __version__)
    enterprise = exercise()["manifest_sha256"]
    if type(enterprise) is not str:
        raise ValueError("missing manifest")
    return dict(hashes, inventory=_inventory_digest(), enterprise=enterprise)


def main() -> int:
    try:
        revision, run, pin = sys.argv[1:]
        if not re.fullmatch("[0-9a-f]{64}", pin):
            raise ValueError("invalid pin")
        raw = sys.stdin.buffer.read(129)
        if not re.fullmatch(b"[0-9a-f]{128}", raw):
            raise ValueError("invalid signature")
        check(
            bytes.fromhex(pin),
            bytes.fromhex(raw.decode("ascii")),
            __version__,
            revision,
            run,
            collect(),
        )
        sys.stdout.buffer.write(_VERIFIED)
    except Exception:
        # Archive and lock parser exceptions may include paths and contents.
        sys.stderr.buffer.write(_FAILED)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
