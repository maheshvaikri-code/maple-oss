"""Disposable arithmetic workers for trusted Studio trials. No OS sandbox."""

from __future__ import annotations

import json
import subprocess
import sys

_TIMEOUT_SECONDS = 3

# Also sent verbatim to pinned site interpreters. Flush each reply because
# a site pipe can stay open for more than one request.
SCRIPT = r"""
import json
import sys

def task(pairs):
    fields = dict(pairs)
    if len(pairs) != 2 or fields.keys() != {"skill", "value"}:
        raise ValueError
    return fields

while True:
    line = sys.stdin.buffer.readline(64)
    if not line:
        break
    if not line.endswith(b"\n"):
        sys.exit(2)
    try:
        request = json.loads(line.decode("ascii"), object_pairs_hook=task)
    except ValueError:
        sys.exit(2)
    if type(request) is not dict:
        sys.exit(2)
    skill, value = request["skill"], request["value"]
    if skill not in ("square", "double") or type(value) is not int or not 0 <= value <= 999:
        sys.exit(2)
    answer = value * value if skill == "square" else value + value
    sys.stdout.buffer.write(b"%d\n" % answer)
    sys.stdout.buffer.flush()
"""


def _validate(skill: str, value: int) -> None:
    if type(skill) is not str or skill not in ("square", "double"):
        raise ValueError("expected square or double")
    if type(value) is not int or not 0 <= value <= 999:
        raise ValueError("expected an integer from 0 to 999")


def verify(skill: str, value: int, line: bytes) -> bool:
    """Accept only the exact decimal reply to a valid task, including LF."""
    _validate(skill, value)
    expected = value**2 if skill == "square" else 2 * value
    return type(line) is bytes and line == f"{expected}\n".encode("ascii")


def run_slot(skill: str, value: int) -> bool:
    """Raise ValueError on invalid tasks. Return False on any worker failure."""
    _validate(skill, value)
    request = json.dumps({"skill": skill, "value": value}, separators=(",", ":"))
    # The fixed program emits at most seven bytes for this single request.
    # run() kills and waits on timeout. Only the scheduler may retry.
    try:
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-S", "-c", SCRIPT],
            input=(request + "\n").encode("ascii"),
            capture_output=True,
            timeout=_TIMEOUT_SECONDS,
            env={},
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return (
        result.returncode == 0
        and not result.stderr
        and verify(skill, value, result.stdout)
    )
