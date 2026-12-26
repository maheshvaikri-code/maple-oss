"""Rehearse SCRAM principal replacement and promotion in a private PG17 pair."""

from __future__ import annotations

import re
import secrets
import tempfile
from contextlib import closing
from dataclasses import replace
from pathlib import Path

from maple.durable import Database, DurableClient, DurableError
from maple.durable.client import definition

from .durable_replication_drill import _require_sync, _scalar, _seed
from .durable_restore_drill import _PLAN, _command, _reconcile, _server


def _login_state(error: BaseException | None) -> str | None:
    try:
        from pg8000 import dbapi
    except ImportError:
        return None

    # pg8000 closes on startup failure. Writing TERMINATE can mask the refusal.
    if isinstance(error, dbapi.InterfaceError) and isinstance(
        error.__cause__, BrokenPipeError
    ):
        error = error.__cause__.__context__
    if not isinstance(error, dbapi.DatabaseError) or not error.args:
        return None
    detail = error.args[0]
    return detail.get("C") if isinstance(detail, dict) else None


def _reject_login(db: Database, state: str) -> None:
    try:
        with closing(db.connect()):
            raise RuntimeError("unexpected login")
    except DurableError as exc:
        if _login_state(exc.__context__) != state:
            raise RuntimeError("expected specific authentication refusal") from None


def _rotate(owner: Database, old: Database) -> None:
    from pg8000 import dbapi

    terminated = False
    try:
        with closing(old.connect()) as conn, closing(conn.cursor()) as cur:
            conn.autocommit = True
            cur.execute("SELECT pg_backend_pid(), maple_v1.allowed('lab','submitter')")
            pid, allowed = cur.fetchone()
            if not allowed:
                raise RuntimeError("session lacked initial grant")
            with owner._transaction() as admin:
                admin.execute("ALTER ROLE sender NOLOGIN")
                admin.execute(
                    "DELETE FROM maple_v1.grants WHERE principal='sender' "
                    "AND workspace='lab' AND role_name='submitter' AND capability=''"
                )
            try:
                cur.execute(
                    "SELECT maple_v1.submit_run('lab','blocked','echo','1','null',%s)",
                    (definition("echo", "1", _PLAN),),
                )
            except dbapi.DatabaseError as exc:
                detail = exc.args[0]
                if detail.get("C") != "P0001" or detail.get("M") != "FORBIDDEN":
                    raise
            else:
                raise RuntimeError("revoked session could still submit")
            with owner._transaction() as admin:
                admin.execute(
                    "SELECT pg_terminate_backend(pid,5000) FROM pg_stat_activity "
                    "WHERE usename='sender' AND pid=%s",
                    (pid,),
                )
                if not admin.fetchone()[0]:
                    raise RuntimeError("termination timed out")
                terminated = True
    except dbapi.InterfaceError as exc:
        # pg8000 may send its close message after the server closed the socket.
        if not terminated or not isinstance(exc.__cause__, BrokenPipeError):
            raise
    if _scalar(owner, "SELECT count(*) FROM pg_stat_activity WHERE usename='sender'"):
        raise RuntimeError("old session survived")
    print("active write denied and session terminated")


def _check_roles(owner: Database, old: Database, new: Database) -> None:
    _reject_login(old, "28000")
    _reject_login(replace(new, password=old.password), "28P01")
    if _scalar(
        owner, "SELECT EXISTS(SELECT FROM maple_v1.grants WHERE principal='sender')"
    ):
        raise RuntimeError("revoked grants present")


def _fence(primary: Path, writer: DurableClient) -> None:
    _command("pg_ctl", "-D", str(primary), "-w", "-m", "fast", "stop")
    if (primary / "postmaster.pid").exists():
        raise RuntimeError("former writer still present")
    try:
        writer.submit("offline", "echo", "1", "offline", _PLAN)
    except DurableError as exc:
        if exc.code != "UNSAFE_SOCKET":
            raise
    else:
        raise RuntimeError("former writer accepted admission")
    print("former writer stopped and admission refused")


def main() -> None:
    """Use no external DSNs, supplied credentials or existing data directories."""
    with tempfile.TemporaryDirectory(prefix="maple-id-") as root:
        # _seed embeds this path in primary_conninfo and Unix sockets are short.
        if not re.fullmatch(r"/[a-zA-Z0-9_./-]{1,78}", root):
            raise RuntimeError("use a short, simple absolute TMPDIR")
        primary, standby = Path(root) / "primary", Path(root) / "standby"
        _seed(primary, standby)
        for data in (primary, standby):
            (data / "pg_hba.conf").write_text(
                "local postgres owner trust\n"
                "local replication replicator trust\n"
                "local postgres sender,successor scram-sha-256\n"
            )
            with (data / "postgresql.conf").open("a") as config:
                config.write(
                    "\nlog_min_error_statement=panic\n"
                    "log_parameter_max_length_on_error=0\n"
                )
        with _server(primary) as source, _server(standby) as peer:
            _require_sync(source)
            if not _scalar(peer, "SELECT pg_is_in_recovery()"):
                raise RuntimeError("expected standby")
            old = replace(source, user="sender", password=secrets.token_hex(32))
            new = replace(source, user="successor", password=secrets.token_hex(32))
            with source._transaction() as cur:
                cur.execute("CREATE ROLE successor LOGIN")
                cur.execute("""
                    CREATE FUNCTION pg_temp.provision(login text, secret text)
                    RETURNS void LANGUAGE plpgsql AS $$
                    BEGIN
                      EXECUTE format('ALTER ROLE %I PASSWORD %L', login, secret);
                    END $$""")
                for db in (old, new):
                    cur.execute(
                        "SELECT pg_temp.provision(%s,%s)", (db.user, db.password)
                    )
            before = DurableClient(old, "lab").submit(
                "before", "echo", "1", "before", _PLAN
            )
            _rotate(source, old)
            source.grant("successor", "lab", "submitter")
            _check_roles(source, old, new)
            writer = DurableClient(new, "lab")
            _require_sync(source)
            after = writer.submit("after", "echo", "1", "after", _PLAN)
            receipts = {"before": before, "after": after}
            _fence(primary, writer)
            _command("pg_ctl", "-D", str(standby), "-w", "promote")
            if _scalar(peer, "SELECT pg_is_in_recovery()"):
                raise RuntimeError("promotion incomplete")
            restored = replace(new, unix_sock=peer.unix_sock)
            _check_roles(peer, replace(old, unix_sock=peer.unix_sock), restored)
            _reconcile(peer, receipts)
            current = DurableClient(restored, "lab")
            if current.submit("after", "echo", "1", "after", _PLAN) != after:
                raise RuntimeError("replacement replay mismatch")
            _reconcile(peer, receipts)
    print("promoted peer verified both receipts and replacement login")


if __name__ == "__main__":
    main()
