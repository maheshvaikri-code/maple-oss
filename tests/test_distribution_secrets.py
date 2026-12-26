"""Exercise the offline distribution gate with synthetic archives."""

from __future__ import annotations

import io
import stat
import tarfile
import zipfile
from pathlib import Path

import pytest

from tools import check_distributions as gate

TOKEN = "ghp_" + "Z" * 36


def wheel(
    path: Path,
    name: str = "private",
    data: bytes = b"clean",
    *,
    link: bool = False,
    comment: bytes = b"",
) -> None:
    with zipfile.ZipFile(path, "w") as archive:
        archive.comment = comment
        member = zipfile.ZipInfo(name)
        if link:
            member.external_attr = stat.S_IFLNK << 16
        archive.writestr(member, data, compress_type=zipfile.ZIP_DEFLATED)


def source(
    path: Path,
    name: str = "private",
    data: bytes = b"clean",
    *,
    link: bool = False,
    comment: bytes = b"",
) -> None:
    with tarfile.open(path, "w:gz") as archive:
        entry = tarfile.TarInfo(name)
        entry.pax_headers = {"comment": comment.decode()}
        if link:
            entry.type = tarfile.LNKTYPE
            entry.linkname = "private"
        else:
            entry.size = len(data)
        archive.addfile(entry, io.BytesIO(data))


@pytest.fixture
def pair(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    monkeypatch.chdir(tmp_path)
    Path("dist").mkdir()
    whl = Path("dist/private.whl")
    tar = Path("dist/private.tar.gz")
    wheel(whl)
    source(tar)
    return whl, tar


def test_clean_pair(pair: tuple[Path, Path]) -> None:
    assert gate.main() == 0
    assert set(Path.cwd().iterdir()) == {Path.cwd() / "dist"}
    assert set(Path("dist").iterdir()) == set(pair)


@pytest.mark.parametrize("index", [0, 1])
@pytest.mark.parametrize(
    "issue",
    ["missing", "corrupt", "filename", "name", "data", "comment", "link", "empty"],
)
def test_reject_and_redact(
    pair: tuple[Path, Path], index: int, issue: str, capsys: pytest.CaptureFixture[str]
) -> None:
    path = pair[index]
    build = (wheel, source)[index]
    if issue == "missing":
        path.unlink()
    elif issue == "corrupt":
        path.write_bytes(b"private")
    elif issue == "filename":
        path.rename(path.with_name(TOKEN + path.name))
    elif issue == "name":
        build(path, name=TOKEN)
    elif issue == "data":
        build(path, data=b"\x00\xff" + TOKEN.encode())
    elif issue == "comment":
        build(path, comment=TOKEN.encode())
    elif issue == "link":
        build(path, link=True)
    elif index:
        with tarfile.open(path, "w:gz"):
            pass
    else:
        with zipfile.ZipFile(path, "w"):
            pass
    finding = issue in {"filename", "name", "data", "comment"}
    assert gate.main() == (1 if finding else 2)
    out, err = capsys.readouterr()
    assert err and TOKEN not in out + err and "private" not in out + err


def test_extra_upload_rejected(pair: tuple[Path, Path]) -> None:
    wheel(pair[0].with_name("another.whl"))
    assert gate.main() != 0


@pytest.mark.parametrize("index", [0, 1])
def test_expansion_limit(
    pair: tuple[Path, Path], index: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gate, "MAX_EXPANDED", 16384)
    assert gate.main() == 0
    (wheel, source)[index](pair[index], data=b"A" * 16385)
    assert gate.main() != 0


def test_archive_size_boundary(
    pair: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    size = max(path.stat().st_size for path in pair)
    monkeypatch.setattr(gate, "MAX_ARCHIVE", size)
    assert gate.main() == 0
    monkeypatch.setattr(gate, "MAX_ARCHIVE", size - 1)
    assert gate.main() == 2


@pytest.mark.parametrize("index", [0, 1])
def test_entry_limit(
    pair: tuple[Path, Path], index: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gate, "MAX_ENTRIES", 1)
    assert gate.main() == 0
    if index:
        with tarfile.open(pair[index], "w:gz") as archive:
            archive.addfile(tarfile.TarInfo("first"))
            archive.addfile(tarfile.TarInfo("second"))
    else:
        with zipfile.ZipFile(pair[index], "a") as wheel_archive:
            wheel_archive.writestr("second", b"clean")
    assert gate.main() == 2


def test_missing_gzip_footer(pair: tuple[Path, Path]) -> None:
    tar = pair[1]
    tar.write_bytes(tar.read_bytes()[:-8])
    assert gate.main() == 2
