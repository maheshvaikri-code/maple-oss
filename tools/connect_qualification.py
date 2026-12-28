# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Exercise only MAPLE's trusted built-in lookups in disposable interpreters."""

from __future__ import annotations

import os
import selectors
import signal
import subprocess
import sys
import time
from contextlib import suppress
from pathlib import Path
from tempfile import TemporaryDirectory

_PROBE = Path(__file__).resolve().with_name("_connect_probe.py")
_NAMES = ("catalog.lookup", "records.lookup", "inventory.lookup")
_TIMEOUT_SECONDS = 15


def _verify(child: subprocess.Popen[bytes], expected: bytes, deadline: float) -> None:
    """Require both pipes to reach EOF and the child to exit within one budget."""
    if child.stdout is None or child.stderr is None:
        raise RuntimeError("missing pipes")
    with selectors.DefaultSelector() as streams:
        streams.register(child.stdout, selectors.EVENT_READ)
        streams.register(child.stderr, selectors.EVENT_READ)
        while streams.get_map():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError
            for key, _ in streams.select(remaining):
                # Read at most one byte beyond the receipt, even on an output flood.
                chunk = os.read(key.fd, len(expected) + 1)
                if not chunk:
                    streams.unregister(key.fd)
                elif key.fileobj is child.stderr or not expected.startswith(chunk):
                    raise ValueError("unexpected probe output")
                else:
                    expected = expected[len(chunk) :]
    if expected or child.wait(timeout=deadline - time.monotonic()) != 0:
        raise ValueError("probe failed")


def _run(name: str) -> None:
    with TemporaryDirectory() as directory, subprocess.Popen(
        [sys.executable, "-I", "-B", str(_PROBE), name],
        cwd=directory,
        env={},
        close_fds=True,
        start_new_session=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ) as child:
        try:
            _verify(
                child,
                f"{name} OK\n".encode("ascii"),
                time.monotonic() + _TIMEOUT_SECONDS,
            )
        except BaseException:
            # Also stop descendants retaining a pipe after their parent exited.
            with suppress(ProcessLookupError):
                os.killpg(child.pid, signal.SIGKILL)
            raise


def main() -> int:
    try:
        if os.name != "posix" or len(sys.argv) != 1:
            raise ValueError("expected POSIX and no arguments")
        for name in _NAMES:
            _run(name)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        print("Connect qualification failed", file=sys.stderr)
        return 1
    sys.stdout.buffer.write(b'{"checks":9,"connectors":3,"passed":true}\n')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
