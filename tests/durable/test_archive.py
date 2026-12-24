"""Custodian storage under independently supplied audit pins."""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from threading import Event as Signal

import pytest

from maple.durable.archive import eligible, publish, read_batch
from maple.durable.audit import Anchor, Event, seal
from maple.durable.db import DurableError

EVENT = Event(8, 110, "op1", "grant", "role2", "allowed")
DATA, PIN = seal("lab", "c1", (EVENT,))


@pytest.fixture
def store(tmp_path: Path) -> Path:
    if os.name != "posix":
        pytest.skip("requires POSIX permissions and descriptor-relative paths")
    root = tmp_path.resolve() / "audit"
    root.mkdir(mode=0o700)
    return root


def write(root: Path, data: bytes = DATA, pin: Anchor = PIN) -> None:
    publish(root, data, pin, now=120, retention_seconds=10, held=False)


def test_reject_before_publication(store: Path) -> None:
    for now, held in ((119, False), (120, True), (0, False)):
        with pytest.raises(DurableError):
            publish(store, DATA, PIN, now=now, retention_seconds=10, held=held)
    with pytest.raises(DurableError):
        write(store, DATA[:-1])
    with pytest.raises(DurableError):
        read_batch(store, replace(PIN, workspace="../other"))
    assert not list(store.iterdir())


def test_readback_policy_and_no_clobber(store: Path) -> None:
    with pytest.raises(DurableError, match="ARCHIVE_MISSING"):
        eligible(store, PIN, now=120, retention_seconds=10, held=False)
    write(store)
    (file,) = store.iterdir()
    inode = file.stat().st_ino
    assert file.stat().st_mode & 0o777 == 0o600
    write(store)
    with pytest.raises(DurableError, match="AUDIT_ALTERED"):
        write(store, *seal("lab", "c1", (replace(EVENT, actor="op2"),)))
    assert file.stat().st_ino == inode
    assert read_batch(store, PIN) == DATA
    assert eligible(store, PIN, now=120, retention_seconds=10, held=False)
    assert not eligible(store, PIN, now=119, retention_seconds=10, held=False)
    assert not eligible(store, PIN, now=120, retention_seconds=10, held=True)
    for damaged in (DATA[:-1], DATA.replace(b"op1", b"op2"), b"a" * (2**21 + 1)):
        file.write_bytes(damaged)
        with pytest.raises(DurableError):
            eligible(store, PIN, now=120, retention_seconds=10, held=False)
        with pytest.raises(DurableError):
            write(store)
        assert file.read_bytes() == damaged


def test_names_preserve_context(store: Path) -> None:
    for ws, cut in (("a-b", "c"), ("a", "b-c"), ("A", "b-c"), ("a" * 100, "b" * 100)):
        data, pin = seal(ws, cut, (EVENT,))
        write(store, data, pin)
        assert read_batch(store, pin) == data
    assert len(list(store.iterdir())) == 4


def test_directory_checks(store: Path) -> None:
    alias = store.parent / "alias"
    alias.symlink_to(store.parent)
    for root in (alias / store.name, alias, Path("audit"), store / ".." / store.name):
        with pytest.raises(DurableError):
            write(root)
    store.chmod(0o750)
    with pytest.raises(DurableError):
        write(store)
    assert not list(store.iterdir())


@pytest.mark.parametrize("kind", ["symlink", "hardlink", "public", "fifo"])
def test_unsafe_files(store: Path, kind: str) -> None:
    write(store)
    (file,) = store.iterdir()
    other = store.parent / "source"
    file.rename(other)
    if kind == "symlink":
        file.symlink_to(other)
    elif kind == "hardlink":
        os.link(other, file)
    elif kind == "public":
        file.write_bytes(DATA)
        file.chmod(0o644)
    else:
        os.mkfifo(file, mode=0o600)
    with pytest.raises(DurableError):
        read_batch(store, PIN)
    with pytest.raises(DurableError):
        write(store)
    assert other.read_bytes() == DATA


def test_interrupted_sync(store: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(fd: int) -> None:
        raise OSError("disk error")

    with monkeypatch.context() as patch:
        patch.setattr(os, "fsync", fail)
        with pytest.raises(DurableError, match="ARCHIVE_IO"):
            write(store)
    assert not list(store.iterdir())
    write(store)
    assert read_batch(store, PIN) == DATA


def test_competing_publish(store: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ready, resume = Signal(), Signal()
    sync = os.fsync

    def paused(fd: int) -> None:
        ready.set()
        assert resume.wait(timeout=5)
        sync(fd)

    monkeypatch.setattr(os, "fsync", paused)
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(write, store)
        try:
            assert ready.wait(timeout=5)
            with pytest.raises(DurableError, match="ARCHIVE_PENDING"):
                write(store)
            with pytest.raises(DurableError, match="ARCHIVE_PENDING"):
                read_batch(store, PIN)
        finally:
            resume.set()
        future.result()
    assert read_batch(store, PIN) == DATA


def test_directory_sync_failure_preserves_copy_for_retry(
    store: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sync = os.fsync
    calls = []

    def fail_second(fd: int) -> None:
        calls.append(fd)
        if len(calls) == 2:
            raise OSError("sync failed")
        sync(fd)

    with monkeypatch.context() as patch:
        patch.setattr(os, "fsync", fail_second)
        with pytest.raises(DurableError, match="ARCHIVE_IO"):
            write(store)
    (file,) = store.iterdir()
    inode = file.stat().st_ino
    assert file.read_bytes() == DATA
    write(store)
    assert file.stat().st_ino == inode
    assert read_batch(store, PIN) == DATA


def test_crash_leaves_partial_stage_for_inspection(
    store: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def interrupted(*args: object, **kwargs: object) -> None:
        raise OSError("crash during cleanup")

    with monkeypatch.context() as patch:
        patch.setattr(os, "unlink", interrupted)
        with pytest.raises(DurableError, match="ARCHIVE_IO"):
            write(store)
    before = {path: path.read_bytes() for path in store.iterdir()}
    assert len(before) == 2
    with pytest.raises(DurableError, match="ARCHIVE_PENDING"):
        write(store)
    with pytest.raises(DurableError, match="ARCHIVE_PENDING"):
        eligible(store, PIN, now=120, retention_seconds=10, held=False)
    assert {path: path.read_bytes() for path in store.iterdir()} == before


def test_non_posix_storage_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from types import SimpleNamespace

    from maple.durable import archive

    monkeypatch.setattr(archive, "os", SimpleNamespace(name="nt"))
    with pytest.raises(DurableError, match="UNSAFE_ARCHIVE"):
        write(tmp_path)
    assert not list(tmp_path.iterdir())
