"""Scan the committed HEAD tree and optionally each outgoing Git snapshot."""

from __future__ import annotations

import re
import subprocess
import sys

# The exact published AWS example is also used by the state-plane tests.
PATTERN = re.compile(
    rb"-----BEGIN (?:(?:RSA|DSA|EC|OPENSSH|ENCRYPTED) )?PRIVATE KEY-----"
    rb"|-----BEGIN PGP "
    rb"PRIVATE KEY BLOCK-----"
    rb"|(?:gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{82})"
    rb"|(?:AKIA(?!IOSFODNN7EXAMPLE)|ASIA)[A-Z0-9]{16}"
    rb"|AIza[A-Za-z0-9_-]{35}"
    rb"|sk-[A-Za-z0-9_-]{24}"
    rb"|[sr]k_live_[A-Za-z0-9]{24}"
    rb"|xox[baprs]-[A-Za-z0-9-]{20}"
    rb"|npm_[A-Za-z0-9]{36}|pypi-[A-Za-z0-9_-]{50}"
)
MAX_BATCH_BYTES = 32 * 1024 * 1024


def has_secret(data: bytes) -> bool:
    """Check uncompressed bytes, including non-text data, for credential formats."""
    return PATTERN.search(data) is not None


def git(*args: str, data: bytes = b"") -> bytes:
    return subprocess.run(
        ["git", "--no-replace-objects", *args],
        input=data,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        check=True,
        timeout=60,
    ).stdout


def snapshots(args: list[str]) -> list[str]:
    head = git("rev-parse", "--verify", "HEAD^{commit}").decode("ascii").strip()
    if not args:
        return [head]
    if len(args) != 2 or args[0] != "--base":
        raise ValueError
    base = args[1].lower()
    if not re.fullmatch("[0-9a-f]{40}|[0-9a-f]{64}", base) or len(base) != len(head):
        raise ValueError
    if git("rev-parse", "--is-shallow-repository").strip() != b"false":
        raise ValueError
    if git("cat-file", "-t", base).strip() != b"commit":
        raise ValueError
    outgoing = git("rev-list", head, "^" + base, "--").decode("ascii").splitlines()
    return outgoing or [head]


def check_batch(blobs: dict[bytes, int]) -> str | None:
    output = git("cat-file", "--batch", data=b"".join(oid + b"\n" for oid in blobs))
    offset = 0
    for oid, size in blobs.items():
        header = oid + b" blob " + str(size).encode() + b"\n"
        if not output.startswith(header, offset):
            raise ValueError
        offset += len(header)
        if has_secret(output[offset : offset + size]):
            return oid.decode("ascii")
        offset += size
        if not output.startswith(b"\n", offset):
            raise ValueError
        offset += 1
    if offset != len(output):
        raise ValueError
    return None


def scan(commits: list[str]) -> str | None:
    seen: set[bytes] = set()
    batch: dict[bytes, int] = {}
    total = 0
    for commit in commits:
        if has_secret(git("cat-file", "commit", commit)):
            return commit
        tree = git("ls-tree", "-rlz", "--full-tree", commit)
        if has_secret(tree):
            return commit
        for entry in tree.rstrip(b"\0").split(b"\0") if tree else ():
            _, kind, oid, length = entry.split(b"\t", 1)[0].split()
            if kind == b"commit" or oid in seen:
                continue
            size = int(length)
            if kind != b"blob" or not 0 <= size <= MAX_BATCH_BYTES:
                raise ValueError
            if total + size > MAX_BATCH_BYTES or len(batch) >= 4096:
                if finding := check_batch(batch):
                    return finding
                batch.clear()
                total = 0
            batch[oid] = size
            total += size
            seen.add(oid)
    return check_batch(batch) if batch else None


def main() -> int:
    if sys.argv[1:] == ["--help"]:
        print(__doc__, "Usage: python tools/check_secrets.py [--base FULL_SHA]")
        return 0
    try:
        commits = snapshots(sys.argv[1:])
        finding = scan(commits)
    except (ValueError, OSError, subprocess.SubprocessError):
        print(
            "Secret scan incomplete. Check Git history, object sizes and --base FULL_SHA.",
            file=sys.stderr,
        )
        return 2
    if finding:
        print(
            f"Potential credential in Git object {finding}. Rotate and investigate.",
            file=sys.stderr,
        )
        return 1
    print(f"Secret scan clean across {len(commits)} commit(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
