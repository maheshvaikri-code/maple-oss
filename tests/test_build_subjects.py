# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Exercise archive identity and content verification without installing files."""

from __future__ import annotations

import base64
import io
import os
import tarfile
import zipfile
from hashlib import sha256
from pathlib import Path

import pytest

from tools import check_distributions
from tools._build_subjects import subjects

_ROOT = "maple_oss-2.2.0"
_INFO = _ROOT + ".dist-info/"
_META = b"Metadata-Version: 2.4\nName: maple-oss\nVersion: 2.2.0\n\n"
_WHEEL = _ROOT + "-py3-none-any.whl"
_SOURCE = _ROOT + ".tar.gz"
_RUNTIME = {"maple/__init__.py": b"example\n", "maple/data/schema.sql": b"sample\r\n"}
_LEGAL = {"LICENSE": b"license\n", "NOTICE": b"notice\n"}
_BUILD = {
    name: b"input" for name in ("pyproject.toml", "setup.py", "MANIFEST.in", "VERSION")
}
_ENTRIES = (
    b"[console_scripts]\nmaple = maple.cli:main\n"
    b"maple-observe = maple.observe.__main__:main\n"
)


def _archive(
    root: Path, wheel: bool, change: str = "", data: bytes | None = None
) -> None:
    files = dict(_RUNTIME)
    if wheel:
        files.update({_INFO + "licenses/" + k: v for k, v in _LEGAL.items()})
        files[_INFO + "WHEEL"] = (
            b"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n"
        )
        files[_INFO + "METADATA"] = _META
        files[_INFO + "entry_points.txt"] = _ENTRIES
        files[_INFO + "top_level.txt"] = b"maple\n"
    else:
        files.update(_LEGAL)
        files.update(_BUILD)
        files["PKG-INFO"] = _META
        files["docs/test example.txt"] = b"documentation"
    if change and change != _INFO + "RECORD":
        if data is None:
            del files[change]
        else:
            files[change] = data
    if wheel:
        record = _INFO + "RECORD"
        lines = []
        for key, value in files.items():
            checksum = (
                base64.urlsafe_b64encode(sha256(value).digest()).decode().rstrip("=")
            )
            lines.append(f"{key},sha256={checksum},{len(value)}\r\n")
        lines.append(record + ",,\r\n")
        files[record] = "".join(lines).encode() if change != record else data or b""
        with zipfile.ZipFile(root / "dist" / _WHEEL, "w") as archive:
            for key, value in files.items():
                archive.writestr(key, value)
    else:
        with tarfile.open(root / "dist" / _SOURCE, "w:gz") as source:
            for key, value in files.items():
                member = tarfile.TarInfo(_ROOT + "/" + key)
                member.size = len(value)
                source.addfile(member, io.BytesIO(value))


@pytest.fixture
def checkout(tmp_path: Path) -> Path:
    for name, data in {**_RUNTIME, **_LEGAL, **_BUILD}.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    (tmp_path / "dist").mkdir()
    _archive(tmp_path, True)
    _archive(tmp_path, False)
    return tmp_path


def _reject(root: Path, version: str = "2.2.0") -> None:
    with pytest.raises(ValueError, match="^build verification failed$"):
        subjects(root, version)


def test_pair_digests_and_ignored_caches(checkout: Path) -> None:
    cache = checkout / "maple" / "__pycache__"
    cache.mkdir()
    (cache / "generated.pyc").touch()
    paths = {
        "wheel": "dist/" + _WHEEL,
        "sdist": "dist/" + _SOURCE,
        "license": "LICENSE",
        "notice": "NOTICE",
    }
    assert subjects(checkout, "2.2.0") == {
        key: sha256((checkout / path).read_bytes()).hexdigest()
        for key, path in paths.items()
    }


@pytest.mark.parametrize("wheel", [True, False])
@pytest.mark.parametrize(
    "key,value",
    [
        ("maple/__init__.py", None),
        ("maple/data/schema.sql", b"sample\n"),
        ("maple/extra.py", b"data"),
        ("maple/x.PYC", b"bytecode"),
        ("maple/data", b"file"),
        ("maple/../evil", b"file"),
        ("maple/./test", b"file"),
        ("maple//test", b"file"),
        ("maple/__INIT__.py", b"file"),
        ("maple/other\\file", b"file"),
    ],
)
def test_runtime_drift(
    checkout: Path, wheel: bool, key: str, value: bytes | None
) -> None:
    _archive(checkout, wheel, key, value)
    _reject(checkout)


@pytest.mark.parametrize("wheel", [True, False])
@pytest.mark.parametrize(
    "bad",
    [
        b"",
        _META.replace(b"2.2.0", b"2.2.1"),
        _META.replace(b"maple-oss", b"other"),
        b"Name: maple-oss\n" + _META,
        b"Version: 2.2.0\n" + _META,
    ],
)
def test_identity(checkout: Path, wheel: bool, bad: bytes) -> None:
    _archive(checkout, wheel, _INFO + "METADATA" if wheel else "PKG-INFO", bad)
    _reject(checkout)


@pytest.mark.parametrize("wheel", [True, False])
@pytest.mark.parametrize("key", ["LICENSE", "NOTICE"])
def test_legal(checkout: Path, wheel: bool, key: str) -> None:
    _archive(
        checkout, wheel, (_INFO + "licenses/" if wheel else "") + key, b"substitute"
    )
    _reject(checkout)


@pytest.mark.parametrize(
    "key,value",
    [
        (_INFO + "entry_points.txt", _ENTRIES.replace(b"maple.cli", b"other")),
        (_INFO + "WHEEL", b"Tag: other\n"),
        (_INFO + "top_level.txt", b"other\n"),
        (_INFO + "RECORD", b"unknown,,\n"),
        (_INFO + "RECORD", (_INFO + "RECORD,,\n").encode()),
        (_INFO + "extra", b"unknown"),
        ("unexpected.pth", b"other"),
    ],
)
def test_wheel_metadata(checkout: Path, key: str, value: bytes) -> None:
    _archive(checkout, True, key, value)
    _reject(checkout)


@pytest.mark.parametrize(
    "path",
    [
        "docs/../file",
        "DOCS/other",
        "docs/test example.txt/child",
        "docs/other.PYO",
        "docs/__pycache__/test",
        "docs/odd.",
        "docs/a:b",
    ],
)
def test_source_nonruntime_paths(checkout: Path, path: str) -> None:
    _archive(checkout, False, path, b"bad")
    _reject(checkout)


def test_duplicate_wheel_name(checkout: Path) -> None:
    with zipfile.ZipFile(checkout / "dist" / _WHEEL, "a") as wheel:
        with pytest.warns(UserWarning):
            wheel.writestr("maple/__init__.py", b"example\n")
    _reject(checkout)


@pytest.mark.skipif(os.name != "posix", reason="POSIX symlinks")
@pytest.mark.parametrize(
    "name", ["dist/" + _WHEEL, "dist", "LICENSE", "maple/data", "maple/__init__.py"]
)
def test_symlinks(checkout: Path, name: str) -> None:
    path = checkout / name
    moved = path.rename(checkout / "other")
    path.symlink_to(moved)
    _reject(checkout)


@pytest.mark.parametrize("bad", ["2.2", "02.2.0", "2.2.0\n", "../2.2.0", "2.2.1"])
def test_version(checkout: Path, bad: str) -> None:
    _reject(checkout, bad)


def test_extra_file(checkout: Path) -> None:
    (checkout / "dist" / ".hidden").touch()
    _reject(checkout)


@pytest.mark.parametrize("wheel", [True, False])
def test_oversize(checkout: Path, wheel: bool) -> None:
    path = checkout / "dist" / (_WHEEL if wheel else _SOURCE)
    with path.open("wb") as stream:
        stream.truncate(check_distributions.MAX_ARCHIVE + 1)
    _reject(checkout)


@pytest.mark.parametrize("method", ["_scan", "_source", "_wheel"])
def test_failed_scanner(
    checkout: Path, method: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def finding(data: bytes) -> None:
        raise ValueError("private marker")

    monkeypatch.setattr(check_distributions, method, finding)
    _reject(checkout)


@pytest.mark.parametrize("name", list(_BUILD))
@pytest.mark.parametrize("data", [None, b"changed"])
def test_source_inputs(checkout: Path, name: str, data: bytes | None) -> None:
    _archive(checkout, False, name, data)
    _reject(checkout)


@pytest.mark.parametrize("field", [1, 2])
def test_changed_record_field(checkout: Path, field: int) -> None:
    name = _INFO + "RECORD"
    with zipfile.ZipFile(checkout / "dist" / _WHEEL) as wheel:
        first, rest = wheel.read(name).split(b"\r\n", 1)
    row = first.split(b",")
    row[field] = row[field][:-1] + (b"A" if field == 1 else b"9")
    _archive(checkout, True, name, b",".join(row) + b"\r\n" + rest)
    _reject(checkout)


def test_windows_entry_points(checkout: Path) -> None:
    _archive(
        checkout, True, _INFO + "entry_points.txt", _ENTRIES.replace(b"\n", b"\r\n")
    )
    assert "wheel" in subjects(checkout, "2.2.0")
