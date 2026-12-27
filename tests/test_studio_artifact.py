"""Exercise the standalone verifier, including on hosts without a checkout."""

import hashlib
import os
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

_SCRIPT = Path(__file__).resolve().parents[1] / "tools/studio_artifact.py"
_REV = "a" * 40


def _cli(root: Path, *args: str, success: bool = False) -> str:
    result = subprocess.run(
        [sys.executable, "-I", str(_SCRIPT), *args],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == (0 if success else 1), result.stderr
    if not success:
        assert result.stderr and "Traceback" not in result.stderr
    return result.stdout.strip()


@pytest.mark.parametrize(
    "name,kind",
    [
        ("../outside", tarfile.REGTYPE),
        ("/absolute", tarfile.REGTYPE),
        ("C:/file", tarfile.REGTYPE),
        ("dir\\file", tarfile.REGTYPE),
        ("link", tarfile.SYMTYPE),
        ("link", tarfile.LNKTYPE),
        ("pipe", tarfile.FIFOTYPE),
        ("valid", tarfile.REGTYPE),
        (".git/config", tarfile.REGTYPE),
    ],
)
def test_reject_member_before_writing(tmp_path: Path, name: str, kind: bytes) -> None:
    archive = tmp_path / "bad.tar"
    with tarfile.open(archive, "w", pax_headers={"comment": _REV}) as bundle:
        bundle.addfile(tarfile.TarInfo("valid"))
        member = tarfile.TarInfo(name)
        member.type = kind
        if kind in (tarfile.SYMTYPE, tarfile.LNKTYPE):
            member.linkname = "../outside"
        bundle.addfile(member)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    _cli(tmp_path, "verify", archive.name, digest, _REV, "out")
    assert list(tmp_path.iterdir()) == [archive]


def test_pinned_source_roundtrip(tmp_path: Path) -> None:
    if os.name != "posix":
        _cli(tmp_path, "build", _REV, "invalid.tar")
        assert not list(tmp_path.iterdir())
        return
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*args: str) -> str:
        return subprocess.check_output(
            [
                "git",
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.invalid",
                "-c",
                "commit.gpgSign=false",
                *args,
            ],
            cwd=repo,
            text=True,
            timeout=10,
        ).strip()

    git("init", "-q")
    source = repo / "src/run"
    source.parent.mkdir()
    source.write_bytes(b"original")
    source.chmod(0o755)
    git("add", "src")
    git("commit", "-qm", "original")
    revision = git("rev-parse", "HEAD")
    source.write_bytes(b"local edits")
    for invalid in ("HEAD", revision[:8], git("rev-parse", "HEAD^{tree}")):
        _cli(repo, "build", invalid, "invalid")
        assert not (repo / "invalid").exists()

    archive = tmp_path / "source.tar"
    digest = _cli(repo, "build", revision, str(archive), success=True)
    assert digest == hashlib.sha256(archive.read_bytes()).hexdigest()
    assert digest == _cli(repo, "build", revision, "second.tar", success=True)
    _cli(repo, "build", revision, str(archive))
    _cli(tmp_path, "verify", archive.name, digest, _REV, "out")
    dest = tmp_path / "out"
    assert not dest.exists()
    assert (
        _cli(tmp_path, "verify", archive.name, digest, revision, "out", success=True)
        == digest
    )
    _cli(tmp_path, "verify", archive.name, digest, revision, "out")
    assert dest.stat().st_mode & 0o777 == 0o700
    assert (dest / "src/run").read_bytes() == b"original"
    assert (dest / "src/run").stat().st_mode & 0o100

    archive.write_bytes(archive.read_bytes().replace(b"original", b"modified"))
    _cli(tmp_path, "verify", archive.name, digest, revision, "tampered")
    assert not (tmp_path / "tampered").exists()


@pytest.mark.parametrize("damage", ["append", "truncate", "link", "missing_parent"])
def test_refuse_noncanonical_input(tmp_path: Path, damage: str) -> None:
    archive = tmp_path / "input.tar"
    with tarfile.open(archive, "w", pax_headers={"comment": _REV}) as bundle:
        bundle.addfile(tarfile.TarInfo("original"))
        if damage == "missing_parent":
            bundle.addfile(tarfile.TarInfo("missing/file"))
    if damage == "append":
        with archive.open("ab") as stream:
            stream.write(b"unexpected")
    elif damage == "truncate":
        archive.write_bytes(archive.read_bytes()[:1536])
    elif damage == "link" and os.name == "posix":
        target = archive.rename(tmp_path / "actual")
        archive.symlink_to(target)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    _cli(tmp_path, "verify", archive.name, digest, _REV, "out")
    assert not (tmp_path / "out").exists()
