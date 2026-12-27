"""Private delivery state machine with deterministic times and independent clients."""

from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

import pytest

from tools._studio_dispatch import Queue

AUTHOR = "a" * 32
REVIEWER = "b" * 32


def entry(i: int = 1, cluster: str = "east") -> dict:
    return dict(id=f"{i:032x}", cluster=cluster, code="cpu", status="warning", at=i)


def retry(_: dict) -> None:
    raise OSError


def permanent(_: dict) -> None:
    raise ValueError


if os.name != "posix":

    @pytest.mark.parametrize("existing", [False, True])
    def test_queue_refuses_without_writing(tmp_path: Path, existing: bool) -> None:
        path = tmp_path / "queue"
        if existing:
            path.write_bytes(b"untouched")
        with pytest.raises(ValueError, match="private POSIX queue"):
            Queue(path, "scope")
        assert list(tmp_path.iterdir()) == ([path] if existing else [])
        if existing:
            assert path.read_bytes() == b"untouched"

else:

    @pytest.fixture
    def q(tmp_path: Path) -> Queue:
        tmp_path.chmod(0o700)
        return Queue(tmp_path / "queue", "scope")

    def test_restart_checkpoint_and_gap(q: Queue) -> None:
        q.ingest([entry()], 1)
        subprocess.run(
            [
                sys.executable,
                "-c",
                "from pathlib import Path; import sys; "
                "from tools._studio_dispatch import Queue; "
                "assert Queue(Path(sys.argv[1]), 'scope').deliver(lambda x:None,1)=='sent'",
                str(q.path),
            ],
            check=True,
        )
        q.ingest([entry(2), entry()], 2)
        sent: list[dict] = []
        assert q.deliver(sent.append, 2) == "sent"
        assert sent == [entry(2)]
        for invalid in ([], [entry(3)], [entry(2, "west"), entry()], [entry(2)]):
            with pytest.raises(ValueError):
                q.ingest(invalid, 3)
        q.ingest([entry(2), entry()], 3)
        assert q.deliver(sent.append, 3) == "idle"

    def test_validation_atomic(q: Queue) -> None:
        for patch in (
            dict(id="X" * 32),
            dict(at=True),
            dict(at=3),
            dict(extra=True),
            dict(status="approved"),
            dict(cluster="East"),
            dict(code="pause"),
        ):
            with pytest.raises(ValueError):
                q.ingest([{**entry(2), **patch}, entry()], 2)
        for entries in ([entry(), entry()], [entry(), entry(2)]):
            with pytest.raises(ValueError):
                q.ingest(entries, 2)
        assert q.deliver(permanent, 2) == "idle"

    def test_retry_and_approval(q: Queue) -> None:
        q.ingest([entry(2, "west"), entry()], 2)
        assert q.deliver(retry, 2) == "retry"
        assert q.deliver(permanent, 3) == "dead"
        assert q.deliver(retry, 1001) == "idle"
        assert q.deliver(retry, 1002) == "retry"
        assert q.deliver(retry, 3001) == "idle"
        assert q.deliver(retry, 3002) == "dead"
        ask = {"id": entry()["id"], "op": "requeue"}
        for role, body in (
            ("reviewer", ask),
            ("author", dict(ask, extra=True)),
            ("reader", ask),
        ):
            with pytest.raises(ValueError):
                q.command("east", role, AUTHOR, body, 3002)
        q.command("east", "author", AUTHOR, ask, 3002)
        report = q.report("east", 3002)
        assert AUTHOR not in str(report)
        assert report["counts"] == dict(queued=0, inflight=0, dead=1)
        pending = report["dead"][0]["pending"]
        allow = dict(op="allow", id=pending["id"])
        for cluster, role, member in (
            ("west", "reviewer", REVIEWER),
            ("east", "reviewer", AUTHOR),
            ("east", "author", REVIEWER),
            ("east", "reviewer", "invalid"),
        ):
            with pytest.raises(ValueError):
                q.command(cluster, role, member, allow, 3002)

        def decide(_: int) -> bool:
            try:
                Queue(q.path, "scope").command(
                    "east", "reviewer", REVIEWER, allow, 3003
                )
            except ValueError:
                return False
            return True

        with ThreadPoolExecutor(2) as pool:
            assert sum(pool.map(decide, range(2))) == 1
        assert q.deliver(retry, 3003) == "retry"
        assert q.deliver(retry, 4003) == "retry"
        assert q.deliver(retry, 6003) == "dead"
        assert q.report("west", 6003)["dead"][0]["id"] == entry(2)["id"]

    def test_expiry_deny_and_clock(q: Queue) -> None:
        q.ingest([entry()], 1)
        assert q.deliver(permanent, 1) == "dead"
        ask = dict(op="requeue", id=entry()["id"])
        q.command("east", "author", AUTHOR, ask, 1)
        token = q.report("east", 1)["dead"][0]["pending"]["id"]
        for t in (300001, 300000):
            with pytest.raises(ValueError):
                q.command("east", "reviewer", REVIEWER, dict(op="allow", id=token), t)
        q.command("east", "author", AUTHOR, ask, 300001)
        current = q.report("east", 300001)["dead"][0]["pending"]["id"]
        assert token != current
        q.command("east", "reviewer", REVIEWER, dict(op="deny", id=current), 300001)
        assert q.report("east", 300001)["dead"][0]["pending"] is None
        assert q.deliver(permanent, 300001) == "idle"
        with closing(sqlite3.connect(q.path)) as db:
            assert db.execute("SELECT decision FROM audit").fetchall() == [("deny",)]

    def test_claim_fence(q: Queue) -> None:
        q.ingest([entry()], 1)

        def slow(_: dict) -> None:
            other = Queue(q.path, "scope")
            assert other.deliver(permanent, 30000) == "idle"
            assert other.deliver(retry, 30001) == "retry"

        assert q.deliver(slow, 1) == "idle"
        assert q.deliver(permanent, 32001) == "dead"

    def test_claim_budget_even_on_crash(q: Queue) -> None:
        def crash(_: dict) -> None:
            raise RuntimeError

        q.ingest([entry()], 1)
        for t in (1, 30001, 60001):
            with pytest.raises(RuntimeError):
                q.deliver(crash, t)
        assert q.deliver(retry, 90001) == "idle"
        assert q.report("east", 90001)["counts"]["dead"] == 1

    def test_private_and_bound(q: Queue) -> None:
        with pytest.raises(ValueError):
            Queue(q.path, "other")
        q.path.chmod(0o644)
        with pytest.raises(ValueError):
            q.ingest([], 1)
        q.path.chmod(0o600)
        os.link(q.path, q.path.with_name("alias"))
        with pytest.raises(ValueError):
            q.report("east", 1)

    def test_pressure_and_window_rollover(q: Queue) -> None:
        for n in (200, 399, 598, 797, 996, 1000):
            q.ingest([entry(i) for i in range(n, n - 200, -1)], n)
        latest = [entry(i) for i in range(1001, 801, -1)]
        with pytest.raises(ValueError, match="full"):
            q.ingest(latest, 1001)
        assert q.report("east", 1001)["counts"]["queued"] == 1000
        sent: list[dict] = []
        assert q.deliver(sent.append, 1001) == "sent"
        assert sent == [entry()]
        q.ingest(latest, 1001)
        assert q.report("east", 1001)["counts"]["queued"] == 1000

    @pytest.mark.parametrize("clock", [None, True, -1, 1.5, 2**63])
    def test_clock_rejects_malformed(q: Queue, clock: int) -> None:
        with pytest.raises(ValueError):
            q.report("east", clock)

    def test_full_window_without_overlap_is_not_silently_imported(q: Queue) -> None:
        q.ingest([], 0)
        with pytest.raises(ValueError, match="gap"):
            q.ingest([entry(i) for i in range(200, 0, -1)], 200)
        assert q.report("east", 200)["counts"]["queued"] == 0

    def test_report_rejects_invalid_quarantine(q: Queue) -> None:
        q.ingest([entry()], 1)
        assert q.deliver(permanent, 1) == "dead"
        with closing(sqlite3.connect(q.path)) as db, db:
            db.execute("UPDATE jobs SET status='untrusted'")
        with pytest.raises(ValueError):
            q.report("east", 1)

    @pytest.mark.parametrize(
        "author,expiry", [("invalid", 300001), (AUTHOR, 300002), (AUTHOR, 0)]
    )
    def test_invalid_request_fails_closed(q: Queue, author: str, expiry: int) -> None:
        q.ingest([entry()], 1)
        assert q.deliver(permanent, 1) == "dead"
        q.command("east", "author", AUTHOR, dict(op="requeue", id=entry()["id"]), 1)
        token = q.report("east", 1)["dead"][0]["pending"]["id"]
        with closing(sqlite3.connect(q.path)) as db, db:
            db.execute("UPDATE jobs SET author=?,expires=?", (author, expiry))
        with pytest.raises(ValueError, match="Invalid pending"):
            q.command("east", "reviewer", REVIEWER, dict(op="allow", id=token), 2)

    def test_corrupt_claim_denies_reclaim(q: Queue) -> None:
        q.ingest([entry()], 1)
        with closing(sqlite3.connect(q.path)) as db, db:
            db.execute("UPDATE jobs SET tries=1,claim='bad',due=30001")
        with pytest.raises(ValueError, match="Invalid delivery claim"):
            q.deliver(permanent, 30001)

    def test_concurrent_live_clocks() -> None:
        import tempfile
        import time
        from threading import Barrier

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "queue.db"
            barrier = Barrier(4)

            def now() -> int:
                return time.time_ns() // 1000000

            def work(index: int) -> None:
                client = Queue(path, "scope")
                barrier.wait(timeout=5)
                for _ in range(40):
                    if index:
                        assert client.report("east", now)["counts"]["dead"] == 0
                    else:
                        client.ingest([], now)
                        assert client.deliver(lambda _: None, now) == "idle"

            with ThreadPoolExecutor(4) as pool:
                list(pool.map(work, range(4)))
