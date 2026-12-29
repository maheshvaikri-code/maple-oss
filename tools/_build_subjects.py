# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Verify a captured distribution pair against a stable trusted checkout."""

from __future__ import annotations

import base64
import csv
import io
import re
import stat
import tarfile
import zipfile
from email.parser import BytesHeaderParser
from hashlib import sha256
from pathlib import Path

from tools import check_distributions as scan

_BUILD_INPUTS = ("pyproject.toml", "setup.py", "MANIFEST.in", "VERSION")
_ENTRY_POINTS = (
    b"[console_scripts]\n"
    b"maple = maple.cli:main\n"
    b"maple-observe = maple.observe.__main__:main\n"
)


def _require(valid: bool) -> None:
    if not valid:
        raise ValueError("invalid build subject")


def _read(path: Path, limit: int) -> bytes:
    info = path.lstat()
    _require(stat.S_ISREG(info.st_mode) and info.st_size <= limit)
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    _require(len(data) == info.st_size)
    return data


def _checkout(root: Path) -> dict[str, bytes]:
    remaining = scan.MAX_EXPANDED
    result: dict[str, bytes] = {}
    stack = [root / "maple"]
    while stack:
        directory = stack.pop()
        _require(stat.S_ISDIR(directory.lstat().st_mode))
        for path in directory.iterdir():
            if stat.S_ISDIR(path.lstat().st_mode):
                if path.name != "__pycache__":
                    stack.append(path)
            else:
                _require(len(result) < scan.MAX_ENTRIES)
                data = _read(path, remaining)
                result[path.relative_to(root).as_posix()] = data
                remaining -= len(data)
    _require("maple/__init__.py" in result)
    return result


def _paths(files: list[str], directories: list[str]) -> None:
    # Include implicit directories so file/directory collisions and differently
    # cased parent names cannot alias after installation.
    paths = files + directories
    _require(len(paths) == len(set(paths)))
    parents = set(directories)
    for name in paths:
        _require(len(name) <= 512 and name.count("/") < 16)
        parts = name.split("/")
        for i, part in enumerate(parts):
            _require(
                re.fullmatch(r"[A-Za-z0-9_. -]{1,255}", part) is not None
                and not part.endswith((".", " "))
                and not part.lower().endswith((".pyc", ".pyo"))
                and part.lower() != "__pycache__"
                and not re.fullmatch(
                    r"con|aux|nul|prn|com[0-9]|lpt[0-9]", part.split(".")[0].lower()
                )
            )
            if i:
                parents.add("/".join(parts[:i]))
    _require(len({p.lower() for p in [*parents, *files]}) == len(parents) + len(files))


def _metadata(raw: bytes, version: str) -> None:
    _require(len(raw) <= 1024 * 1024)
    headers = BytesHeaderParser().parsebytes(raw)
    _require(
        not headers.defects
        and headers.get_all("Name") == ["maple-oss"]
        and headers.get_all("Version") == [version]
    )


def _wheel(
    raw: bytes, runtime: dict[str, bytes], legal: dict[str, bytes], version: str
) -> None:
    scan._scan(raw)
    scan._wheel(raw)
    info = f"maple_oss-{version}.dist-info/"
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        _require(
            all(item.orig_filename == item.filename for item in archive.infolist())
        )
        _paths(names, [])
        expected = {
            info + name
            for name in (
                "METADATA",
                "WHEEL",
                "RECORD",
                "entry_points.txt",
                "top_level.txt",
                "licenses/LICENSE",
                "licenses/NOTICE",
            )
        }
        _require(set(names) == runtime.keys() | expected)
        files = {name: archive.read(name) for name in names}
    for name, data in runtime.items():
        _require(files[name] == data)
    for name, data in legal.items():
        _require(files[info + "licenses/" + name] == data)
    _metadata(files[info + "METADATA"], version)
    _require(files[info + "entry_points.txt"].replace(b"\r\n", b"\n") == _ENTRY_POINTS)
    _require(files[info + "top_level.txt"] in (b"maple\n", b"maple\r\n"))
    wheel = BytesHeaderParser().parsebytes(files[info + "WHEEL"])
    _require(
        not wheel.defects
        and wheel.get_all("Wheel-Version") == ["1.0"]
        and wheel.get_all("Root-Is-Purelib") == ["true"]
        and wheel.get_all("Tag") == ["py3-none-any"]
    )
    record = info + "RECORD"
    _require(len(files[record]) <= 2 * 1024 * 1024)
    rows = csv.reader(io.StringIO(files[record].decode("utf-8")), strict=True)
    for name, checksum, length in rows:
        payload = files.pop(name)
        if name == record:
            _require((checksum, length) == ("", ""))
        else:
            digest = (
                base64.urlsafe_b64encode(sha256(payload).digest()).decode().rstrip("=")
            )
            _require(checksum == "sha256=" + digest and length == str(len(payload)))
    _require(not files)


def _source(
    raw: bytes, runtime: dict[str, bytes], inputs: dict[str, bytes], version: str
) -> None:
    scan._scan(raw)
    scan._source(raw)
    prefix = f"maple_oss-{version}"
    expected = {**runtime, **inputs}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        _paths(
            [m.name for m in archive if m.isfile()],
            [m.name for m in archive if m.isdir()],
        )
        found_metadata = False
        for member in archive:
            if member.isdir() and member.name == prefix:
                continue
            _require(member.name.startswith(prefix + "/"))
            name = member.name[len(prefix) + 1 :]
            if member.isdir():
                continue
            if name == "PKG-INFO" or name in inputs or name.startswith("maple/"):
                stream = archive.extractfile(member)
                if stream is None:
                    raise ValueError
                with stream:
                    payload = stream.read()
                if name == "PKG-INFO":
                    _metadata(payload, version)
                    found_metadata = True
                else:
                    _require(payload == expected.pop(name))
        _require(found_metadata and not expected)


def subjects(root: Path, version: str) -> dict[str, str]:
    """Return digests of the same bytes that passed archive and checkout checks."""
    try:
        _require(
            type(version) is str
            and len(version) <= 64
            and re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", version)
            is not None
        )
        _require(stat.S_ISDIR(root.lstat().st_mode))
        directory = root / "dist"
        _require(stat.S_ISDIR(directory.lstat().st_mode))
        first, second = directory.iterdir()
        wheel = f"maple_oss-{version}-py3-none-any.whl"
        source = f"maple_oss-{version}.tar.gz"
        _require({first.name, second.name} == {wheel, source})
        runtime = _checkout(root)
        legal = {
            name: _read(root / name, 1024 * 1024) for name in ("LICENSE", "NOTICE")
        }
        _require(all(legal.values()))
        files = {name.lower(): data for name, data in legal.items()}
        files["wheel"] = _read(directory / wheel, scan.MAX_ARCHIVE)
        files["sdist"] = _read(directory / source, scan.MAX_ARCHIVE)
        _wheel(files["wheel"], runtime, legal, version)
        inputs = {name: _read(root / name, 1024 * 1024) for name in _BUILD_INPUTS}
        _source(files["sdist"], runtime, {**legal, **inputs}, version)
        return {key: sha256(raw).hexdigest() for key, raw in files.items()}
    except Exception:
        # Library errors can disclose paths, archive names and source bytes.
        raise ValueError("build verification failed") from None
