"""Build a pinned source tar at the root of a trusted POSIX Git checkout.

    python -I tools/studio_artifact.py build REVISION ARCHIVE
    python -I tools/studio_artifact.py verify ARCHIVE SHA256 REVISION DESTINATION

Both commands print the lowercase SHA-256 on success. Supply the full lowercase
commit ID and digest via a trusted channel. The Git comment alone authenticates
nothing. Run a separately trusted copy of this script on the receiving host.
Use new output paths under private, trusted parents. Only use a successful
verification's output. The uncompressed archive limit is 64 MiB.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import os
import re
import shutil
import stat
import subprocess
import tarfile
from pathlib import Path

_LIMIT = 64 * 1024 * 1024
_MAX_MEMBERS = 16384


def _source(revision: str) -> bytes:
    # Suppress replacement refs and normalize tar permissions across checkouts.
    git = ["git", "--no-replace-objects", "-c", "tar.umask=0002"]
    if (
        subprocess.check_output(git + ["cat-file", "-t", revision], timeout=15)
        != b"commit\n"
    ):
        raise ValueError("supply a Git commit")
    return subprocess.check_output(
        git + ["archive", "--format=tar", revision], timeout=60
    )


def _validate(bundle: tarfile.TarFile, revision: str, data: bytes) -> None:
    if bundle.pax_headers.get("comment") != revision:
        raise ValueError("Git archive revision mismatch")
    seen: set[str] = set()
    for member in bundle:
        name = member.name
        if (
            len(seen) >= _MAX_MEMBERS
            or not re.fullmatch(r"[a-zA-Z0-9_./ -]{1,512}", name)
            or any(part.lower() in ("", ".", "..", ".git") for part in name.split("/"))
            or name.lower() in seen
            or member.type not in (tarfile.REGTYPE, tarfile.DIRTYPE)
            or member.sparse is not None
            or member.size < 0
            or (member.isdir() and member.size)
            or member.offset_data + member.size > len(data)
        ):
            raise ValueError("unsafe or unsupported archive member")
        seen.add(name.lower())
    # tarfile normally tolerates missing end blocks and ignores trailing data.
    if (
        len(data) % tarfile.BLOCKSIZE
        or len(data) - bundle.offset < 2 * tarfile.BLOCKSIZE
        or any(memoryview(data)[bundle.offset :])
    ):
        raise ValueError("invalid tar end blocks")
    if not seen:
        raise ValueError("empty source archive")


def _extract(bundle: tarfile.TarFile, destination: Path) -> None:
    destination.mkdir(mode=0o700)
    try:
        root = destination.resolve(strict=True)
        for member in bundle:
            target = root / member.name
            if root not in target.resolve().parents:
                raise ValueError("archive path outside destination")
            if member.isdir():
                target.mkdir(mode=0o700)
                continue
            source = bundle.extractfile(member)
            if source is None:
                raise ValueError("missing archive data")
            with source, target.open("xb") as output:
                shutil.copyfileobj(source, output)
                os.fchmod(output.fileno(), 0o700 if member.mode & 0o111 else 0o600)
    except BaseException:
        shutil.rmtree(destination)
        raise


def _run(args: argparse.Namespace) -> str:
    if os.name != "posix":
        raise ValueError("Private artifact handling requires POSIX permissions")
    if not re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", args.revision):
        raise ValueError("supply a full lowercase commit ID")
    archive: Path = args.archive
    if args.command == "build":
        data = _source(args.revision)
    else:
        # Authenticate the exact bounded snapshot that will be parsed and extracted.
        if not stat.S_ISREG(archive.lstat().st_mode):
            raise ValueError("supply a regular archive file")
        with archive.open("rb") as stream:
            data = stream.read(_LIMIT + 1)
    if len(data) > _LIMIT:
        raise ValueError("archive exceeds 64 MiB")
    digest = hashlib.sha256(data).hexdigest()
    if args.command == "verify" and digest != args.sha256:
        raise ValueError("archive SHA-256 mismatch")
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as bundle:
        _validate(bundle, args.revision, data)
        if args.command == "verify":
            _extract(bundle, args.destination)
        else:
            with archive.open("xb") as output:
                os.fchmod(output.fileno(), 0o600)
                output.write(data)
    return digest


def main() -> None:
    """Exit nonzero on any build, verification or extraction failure."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build", help="archive a committed tree")
    build.add_argument("revision")
    build.add_argument("archive", type=Path)
    verify = commands.add_parser("verify", help="check and unpack into a new directory")
    verify.add_argument("archive", type=Path)
    verify.add_argument("sha256")
    verify.add_argument("revision")
    verify.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        print(_run(args))
    except ValueError as error:
        parser.exit(1, f"{error}\n")
    except (tarfile.TarError, subprocess.SubprocessError, OSError) as error:
        parser.exit(
            1,
            f"{args.command} failed ({type(error).__name__}). Check source and output paths.\n",
        )


if __name__ == "__main__":
    main()
