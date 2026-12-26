"""Scan exactly one wheel and one source archive in dist without extraction."""

from __future__ import annotations

import gzip
import io
import os
import stat
import sys
import tarfile
import zipfile
from pathlib import Path

from tools.check_secrets import has_secret

MAX_ARCHIVE = 16 * 1024 * 1024
MAX_EXPANDED = 64 * 1024 * 1024
MAX_ENTRIES = 10000


class _Finding(Exception):
    """A potential credential was detected."""


def _scan(data: bytes) -> None:
    if has_secret(data):
        raise _Finding


def _wheel(raw: bytes) -> None:
    remaining = MAX_EXPANDED
    files = 0
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if len(archive.infolist()) > MAX_ENTRIES:
            raise ValueError
        for entry in archive.infolist():
            kind = stat.S_IFMT(entry.external_attr >> 16)
            expected = stat.S_IFDIR if entry.is_dir() else stat.S_IFREG
            if kind not in (0, expected) or entry.file_size > remaining:
                raise ValueError
            if entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                raise ValueError
            data = archive.read(entry)
            if len(data) != entry.file_size:
                raise ValueError
            _scan(data)
            remaining -= len(data)
            files += int(not entry.is_dir())
    if not files:
        raise ValueError


def _source(raw: bytes) -> None:
    # Bound the entire stream, including extended headers, before parsing tar.
    with gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb") as stream:
        expanded = stream.read(MAX_EXPANDED + 1)
    if len(expanded) > MAX_EXPANDED:
        raise ValueError
    _scan(expanded)
    files = 0
    with tarfile.open(fileobj=io.BytesIO(expanded), mode="r:") as archive:
        for count, entry in enumerate(archive, 1):
            if count > MAX_ENTRIES or not (entry.isfile() or entry.isdir()):
                raise ValueError
            if entry.size < 0 or entry.sparse is not None:
                raise ValueError
            _scan(entry.name.encode("utf-8", "surrogateescape"))
            files += int(entry.isfile())
        # Require end markers and reject hidden concatenated archives.
        if (
            not files
            or archive.offset + 1024 > len(expanded)
            or any(expanded[archive.offset :])
        ):
            raise ValueError


def _check_pair(directory: Path) -> None:
    if directory.is_symlink():
        raise ValueError
    wheel, source = directory.iterdir()
    if source.name.endswith(".whl"):
        wheel, source = source, wheel
    if not wheel.name.endswith(".whl") or not source.name.endswith(".tar.gz"):
        raise ValueError
    for path, check in ((wheel, _wheel), (source, _source)):
        if not stat.S_ISREG(path.lstat().st_mode):
            raise ValueError
        _scan(os.fsencode(path.name))
        with path.open("rb") as stream:
            raw = stream.read(MAX_ARCHIVE + 1)
        if len(raw) > MAX_ARCHIVE:
            raise ValueError
        _scan(raw)  # Includes local headers, comments and other archive metadata.
        check(raw)


def main() -> int:
    """Return 0 for a clean pair, 1 for findings, 2 for incomplete scans."""
    try:
        _check_pair(Path("dist"))
    except _Finding:
        print(
            "Potential credential in distribution. Rotate and investigate.",
            file=sys.stderr,
        )
        return 1
    except Exception:
        # Parser errors can include attacker-controlled paths and raw data.
        print(
            "Distribution scan incomplete. Check archive pair, format and limits.",
            file=sys.stderr,
        )
        return 2
    print("Distribution secret scan clean for wheel and source archive.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
