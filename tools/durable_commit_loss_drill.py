"""Cancel synchronous commits in a disposable PostgreSQL 17 replication lab."""

from __future__ import annotations

import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import monotonic, sleep

from maple.durable import Database, DurableError

from .durable_replication_drill import _require_sync, _scalar, _seed
from .durable_restore_drill import _PLAN, _client, _dispatch, _reconcile, _server


def _cancel_commit(db: Database) -> None:
    """Cancel only a sender waiting on replication in this isolated lab."""
    with ThreadPoolExecutor(1) as pool:
        result = pool.submit(_client(db).submit, "single", "echo", "1", "ticket", _PLAN)
        deadline = monotonic() + 5
        while not result.done() and monotonic() < deadline:
            if _scalar(
                db,
                """
                SELECT bool_or(pg_cancel_backend(pid)) FROM pg_stat_activity
                 WHERE datname=current_database() AND usename='sender'
                   AND application_name='maple-durable' AND wait_event='SyncRep'
                   AND state='active' AND lower(query)='commit'
                """,
            ):
                break
            sleep(0.05)
        else:
            raise RuntimeError("sender did not wait for synchronous replication")
        try:
            result.result(timeout=5)
        except DurableError as exc:
            if exc.code != "COMMIT_UNCONFIRMED":
                raise
        else:
            raise RuntimeError("sender received a receipt for an unconfirmed commit")


def main() -> None:
    """Prove that replay cannot acknowledge a locally committed row too soon."""
    root = Path(tempfile.mkdtemp(prefix="maple-commit-", dir="/tmp"))
    print(f"private commit lab retained at {root}", flush=True)
    primary, standby = root / "primary", root / "standby"
    _seed(primary, standby)
    with _server(primary) as owner:
        client = _client(owner)
        with _server(standby):
            _require_sync(owner)
            # A role default can otherwise hide the only commit-loss warning.
            with owner._transaction() as cur:
                cur.execute("ALTER ROLE sender SET client_min_messages='error'")
            if _scalar(client.db, "SHOW client_min_messages") != "warning":
                raise RuntimeError("sender can suppress commit warnings")
            print("sender connection overrides error-only role messages")
        _cancel_commit(owner)
        # A cancelled synchronous wait still leaves the local commit in place.
        # Never use this observer-only snapshot to dispatch work.
        receipt = _scalar(
            owner,
            """
            SELECT (SELECT jsonb_build_object(
                'run_id',run_id,'version',version,'accepted_at',created_at
            ) FROM maple_v1.runs WHERE workspace='lab' AND principal='sender'
              AND submission_key='single')
            """,
        )
        if not receipt:
            raise RuntimeError("missing locally committed receipt")
        rid = receipt["run_id"]
        before = client.history(rid)
        if [event["kind"] for event in before] != ["accepted", "queued"]:
            raise RuntimeError("unexpected initial history")
        print("new submission: COMMIT_UNCONFIRMED, one local row")
        _cancel_commit(owner)
        _reconcile(owner, {"single": receipt})
        if client.history(rid) != before:
            raise RuntimeError("offline replay changed history")
        print("offline replay: COMMIT_UNCONFIRMED, history unchanged")

        with _server(standby) as peer:
            _require_sync(owner)
            confirmed = client.submit("single", "echo", "1", "ticket", _PLAN)
            if confirmed != receipt or client.history(rid) != before:
                raise RuntimeError("recovered submission changed identity or history")
            # Synchronous commit confirms remote flush. Replay can lag flush.
            deadline = monotonic() + 10
            while not _scalar(peer, "SELECT EXISTS (SELECT FROM maple_v1.runs)"):
                if monotonic() >= deadline:
                    raise TimeoutError("standby did not replay the receipt")
                sleep(0.05)
            _reconcile(peer, {"single": receipt})
            if _client(peer).history(rid) != before:
                raise RuntimeError("standby history mismatch")
            print("online replay: original receipt and history on both servers")
            _dispatch(owner, "ticket", rid)
            _reconcile(owner, {"single": receipt})
            print("one eligible task, one verified result")
    print("both servers stopped")


if __name__ == "__main__":
    main()
