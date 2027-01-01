"""Recovery uses a private, scope-bound local PostgreSQL server."""

from __future__ import annotations

import importlib.util
import os
import shutil
from contextlib import ExitStack
from pathlib import Path

import pytest

from tests._studio_graph_cluster import execution
from tools._studio_graph_home import Home, _digest

pytestmark = pytest.mark.skipif(
    os.name != "posix"
    or os.geteuid() == 0
    or not shutil.which("postgres")
    or not shutil.which("initdb")
    or importlib.util.find_spec("pg8000") is None,
    reason="requires unprivileged local PostgreSQL",
)
_SCOPE = ("tenant", "workspace", "development")


def test_reject_unmarked_cluster(tmp_path: Path) -> None:
    data = tmp_path / _digest(["execution", *_SCOPE])
    data.mkdir(mode=0o700)
    with ExitStack() as stack, pytest.raises(ValueError, match="Incomplete"):
        execution(Home(tmp_path, stack, recover=True), stack, *_SCOPE)
    assert not list(data.iterdir())


def test_restart_local_scope_and_refuse_unsafe_reopen(tmp_path: Path) -> None:
    root = tmp_path / "graph ' $(false) home"
    root.mkdir(mode=0o700)
    label = _digest(["execution", *_SCOPE])
    data = root / label
    with ExitStack() as stack:
        home = Home(root, stack, recover=True)
        owner, reopened = execution(home, stack, *_SCOPE)
        assert not reopened and owner.unix_sock
        socket = Path(owner.unix_sock)
        assert socket.parent.stat().st_mode & 0o077 == 0
        with pytest.raises(ValueError, match="running"):
            execution(home, stack, *_SCOPE)
        with owner._transaction() as cur:
            cur.execute("SHOW listen_addresses")
            assert cur.fetchone()[0] == ""
            cur.execute("CREATE TABLE receipt AS SELECT 42 AS value")
    assert not socket.parent.exists()
    assert not (data / "postmaster.pid").exists()
    with ExitStack() as stack:
        home = Home(root, stack, recover=True)
        owner, reopened = execution(home, stack, *_SCOPE)
        assert reopened and owner.unix_sock != str(socket)
        with owner._transaction() as cur:
            cur.execute("SELECT value FROM receipt")
            assert cur.fetchone()[0] == 42
        stage, reopened = execution(home, stack, *_SCOPE[:2], "staging")
        assert not reopened
        with stage._transaction() as cur:
            cur.execute("SELECT to_regclass('public.receipt')")
            assert cur.fetchone()[0] is None

    def refused() -> None:
        with ExitStack() as stack, pytest.raises((OSError, ValueError)):
            execution(Home(root, stack, recover=True), stack, *_SCOPE)
        assert not (data / "postmaster.pid").exists()

    saved = data.rename(tmp_path / "saved")
    refused()
    stage_dir = root / _digest(["execution", "tenant", "workspace", "staging"])
    stage_dir.rename(data)
    refused()
    data.rename(stage_dir)
    saved.rename(data)
    version = data / "PG_VERSION"
    major = version.read_bytes()
    version.write_bytes(b"999\n")
    refused()
    version.write_bytes(major)
    config = data / "postgresql.conf"
    config.chmod(0o644)
    refused()
    config.chmod(0o600)
    link = data / "base" / "link"
    link.symlink_to(config)
    refused()
    link.rename(tmp_path / "alias")
    os.link(config, tmp_path / "hardlink")
    refused()
    (tmp_path / "hardlink").unlink()
    with config.open("a") as stream:
        stream.write("\n# changed\n")
    refused()


def test_opt_in_required_and_failed_start_releases_socket(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tests import _studio_graph_cluster as cluster

    with ExitStack() as stack, pytest.raises(ValueError, match="persistent"):
        execution(Home(tmp_path, stack), stack, *_SCOPE)
    assert not (tmp_path / _digest(["execution", *_SCOPE])).exists()
    with ExitStack() as stack:
        execution(Home(tmp_path, stack, recover=True), stack, *_SCOPE)
    with monkeypatch.context() as patch:
        patch.setattr(cluster, "_START_TIMEOUT", 0.5)
        patch.setattr(Path, "is_socket", lambda self: False)
        with ExitStack() as stack, pytest.raises(TimeoutError):
            execution(Home(tmp_path, stack, recover=True), stack, *_SCOPE)
    with ExitStack() as stack:
        home = Home(tmp_path, stack, recover=True)
        _, reopened = execution(home, stack, *_SCOPE)
        assert reopened
