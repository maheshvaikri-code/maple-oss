"""Run python -m tools.studio_multisite_drill. Disposable local PostgreSQL 17 only.

A trusted supervisor simulates operator approval separately for each handoff.
No external addresses, operator credentials, or existing clusters are accepted.
"""

from __future__ import annotations

import hashlib
import json
import secrets
import shutil
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

from maple.durable import Database
from tools._studio_handoff import run
from tools._studio_lifecycle import Life
from tools._studio_region import Snapshot, capture, check_peer, check_promoted
from tools._studio_regional_gateway import depart, resume, seed
from tools._studio_replica import _await_replay, _fence, replica
from tools.durable_replication_drill import _require_sync, _scalar
from tools.durable_restore_drill import _command, _server


def _archive(path: Path) -> str:
    source = Path(__file__).resolve().parents[1]
    with ZipFile(path, "x") as archive:
        archive.writestr("tools/__init__.py", "")
        for package in ("maple", "tools"):
            for item in sorted((source / package).rglob("*.py")):
                if item.is_symlink() or not item.is_file():
                    raise RuntimeError("Expected regular gateway sources")
                archive.write(item, item.relative_to(source))
    path.chmod(0o400)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _child() -> None:
    cfg = json.load(sys.stdin)
    db = Database("owner", "postgres", unix_sock=cfg["socket"])
    token = cfg["token"]
    if cfg["phase"] == "depart":
        seed(db, token)
        result = depart(db, token)
    elif cfg["phase"] == "resume":
        result = resume(db, token, cfg["prior"])
    elif cfg["phase"] == "drain":
        life = Life(db, "demo", "lab")
        owner = secrets.token_hex(16)
        epoch = life.acquire(owner, token, "embedded", 5)
        if life.claim(owner, epoch) is not None:
            raise RuntimeError("Unexpected repeated work")
        life.release(owner, epoch)
        report = life.report()
        if report["live"]:
            raise RuntimeError("Unexpected live lease")
        result = {key: report[key] for key in ("epoch", "done", "generation")}
    else:
        raise ValueError("Unexpected phase")
    receipt = json.dumps(result)
    if len(receipt) > 4096:
        raise RuntimeError("Oversized gateway receipt")
    print(receipt)


def _gateway(
    archive: Path,
    pin: str,
    db: Database,
    token: str,
    phase: str,
    prior: dict | None = None,
) -> dict:
    if hashlib.sha256(archive.read_bytes()).hexdigest() != pin:
        raise RuntimeError("Gateway archive changed")
    cfg = dict(socket=db.unix_sock, token=token, phase=phase, prior=prior)
    child = subprocess.run(
        [
            sys.executable,
            "-I",
            "-B",
            "-c",
            "import sys; sys.path.insert(0, sys.argv[1]); "
            "from tools.studio_multisite_drill import _child; _child()",
            str(archive),
        ],
        env={},
        cwd=archive.parent,
        timeout=20,
        input=json.dumps(cfg).encode("ascii"),
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    if child.returncode or len(child.stdout) > 4096:
        raise RuntimeError("Gateway failed")
    result = json.loads(child.stdout)
    if not isinstance(result, dict):
        raise RuntimeError("Invalid gateway receipt")
    return result


def _timeline(db: Database) -> int:
    return int(
        _scalar(db, "SELECT left(pg_walfile_name(pg_current_wal_flush_lsn()), 8)"), 16
    )


def _handoff(
    source: Database,
    peer: Database,
    archive: Path,
    pin: str,
    token: str,
    *,
    rebuilt: bool,
) -> tuple[list[str], dict, int]:
    root = archive.parent
    writer = root / ("standby" if rebuilt else "primary")
    destination = root / ("rebuilt" if rebuilt else "standby")
    offline = root / "offline"
    snapshot: Snapshot
    prior = {}
    receipt: dict = {}

    def prepare() -> bool:
        nonlocal snapshot, prior
        if not rebuilt:
            prior = _gateway(archive, pin, source, token, "depart")
        snapshot = capture(source)
        _await_replay(peer, snapshot.lsn)
        return True

    def fence() -> bool:
        _fence(source, writer)
        return True

    def verify(stage: str) -> bool:
        if hashlib.sha256(archive.read_bytes()).hexdigest() != pin:
            return False
        if rebuilt and (
            (root / "primary").exists()
            or not (root / "retired" / "PG_VERSION").is_file()
        ):
            return False
        if stage != "before" and (
            writer.exists()
            or not (offline / "PG_VERSION").is_file()
            or (offline / "postmaster.pid").exists()
            or (offline / ".s.PGSQL.5432").exists()
        ):
            return False
        if stage == "promoted":
            return check_promoted(peer, snapshot)
        return check_peer(peer, snapshot)

    def promote() -> bool:
        _command("pg_ctl", "-w", "-t", "30", "-D", str(destination), "promote")
        return True

    def reopen() -> bool:
        nonlocal receipt
        if rebuilt:
            receipt = _gateway(archive, pin, peer, token, "drain")
            return receipt == dict(epoch=3, done=12, generation=2)
        receipt = _gateway(archive, pin, peer, token, "resume", prior)
        return receipt == dict(epoch=2, done=12, retried=1)

    exercise = secrets.token_hex(16)
    evidence = run(
        root,
        exercise,
        exercise,
        prepare=prepare,
        fence=fence,
        verify=verify,
        promote=promote,
        reopen=reopen,
    )
    return evidence["steps"], receipt, _timeline(peer)


def _rebuild(root: Path) -> None:
    # Cold seed from the new timeline. Never bring the first writer back.
    writer, peer = root / "standby", root / "rebuilt"
    _command("pg_ctl", "-w", "-t", "30", "-D", str(writer), "-m", "fast", "stop")
    (root / "offline").rename(root / "retired")
    shutil.copytree(writer, peer)
    with (peer / "postgresql.conf").open("a") as config:
        config.write(
            f"\nprimary_conninfo='host={writer} port=5432 user=replicator "
            "application_name=maple_peer connect_timeout=2'\n"
        )
    (peer / "standby.signal").touch()
    with (writer / "postgresql.conf").open("a") as config:
        config.write("\nsynchronous_standby_names='FIRST 1 (maple_peer)'\n")


def qualify() -> dict:
    """Recover one unsettled reservation and prove the drained pool survives a rebuild."""
    with replica() as pair:
        root = pair._root.resolve()
        archive = root / "gateway.zip"
        pin = _archive(archive)
        token = secrets.token_hex(32)
        initial = _timeline(pair.primary)
        first, recovery, current = _handoff(
            pair.primary, pair.standby, archive, pin, token, rebuilt=False
        )
        _rebuild(root)
        with _server(root / "standby") as source, _server(root / "rebuilt") as peer:
            _require_sync(source)
            second, drained, final = _handoff(
                source, peer, archive, pin, token, rebuilt=True
            )
    return dict(
        handoffs=[first, second],
        timelines=[initial, current, final],
        recovery=recovery,
        rebuilt=drained,
    )


if __name__ == "__main__":
    print(json.dumps(qualify(), sort_keys=True))
