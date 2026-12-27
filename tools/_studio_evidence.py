"""Offline, detached audit witnesses and key rotation for native Studio."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from pathlib import Path
from typing import Any, Iterator

from tools._studio_custody import Custody
from tools._studio_directory import _text
from tools._studio_native import NativeDirectory
from tools._studio_shared import _configuration, _private


def rotate(store: NativeDirectory, new_config: Path) -> None:
    """Atomically retire the old key. Restart clients with the new configuration."""
    if isinstance(store, Custody):
        store.require_maintenance()
    db, key = _configuration(new_config)
    if db != store._database or hmac.compare_digest(key, store._key):
        raise ValueError("Use the same database configuration and a fresh key")
    next_id = hashlib.sha256(key).hexdigest()
    with store._cursor(write=True) as cur:
        cur.execute(
            "SELECT 1 FROM audit WHERE actor='maintenance' AND action='rotate' AND target=%s LIMIT 1",
            (next_id,),
        )
        if cur.fetchone():
            raise ValueError("Retired directory key")
        cur.execute(
            "UPDATE state SET key_id=%s WHERE tenant=%s", (next_id, store.tenant)
        )
        cur.execute(
            """INSERT INTO audit(at,actor,action,target)
                     VALUES(floor(extract(epoch FROM clock_timestamp()))::bigint,
                            'maintenance','rotate',%s)""",
            (store._key_id,),
        )


def _line(**fields: object) -> bytes:
    return (json.dumps(fields, separators=(",", ":"), sort_keys=True) + "\n").encode(
        "ascii"
    )


def _header(tenant: str) -> bytes:
    return _line(format="maple.studio.audit/1", tenant=_text(tenant))


def _history(cur: Any, tenant: str) -> Iterator[bytes]:
    # Keep the snapshot stable under the state lock and bound driver buffering.
    yield _header(tenant)
    cur.execute("""DECLARE audit_export NO SCROLL CURSOR FOR
           SELECT rowid,at,actor,action,target FROM audit ORDER BY rowid""")
    while True:
        cur.execute("FETCH FORWARD 512 FROM audit_export")
        rows = cur.fetchall()
        if not rows:
            return
        for rowid, at, actor, action, target in rows:
            yield _line(rowid=rowid, at=at, actor=actor, action=action, target=target)


def _check(actual: str, witness: str) -> None:
    if (
        not isinstance(witness, str)
        or not witness.isascii()
        or not hmac.compare_digest(actual, witness)
    ):
        raise ValueError("Audit witness mismatch")


def archive(store: NativeDirectory, path: Path) -> str:
    """Write private NDJSON and return a detached HMAC to keep independently."""
    if isinstance(store, Custody):
        store.require_maintenance()
    mac = hmac.new(store._key, digestmod="sha256")
    try:
        with store._cursor() as cur, os.fdopen(
            _private(path, write=True), "wb"
        ) as stream:
            for line in _history(cur, store.tenant):
                stream.write(line)
                mac.update(line)
            stream.flush()
            os.fsync(stream.fileno())
    except OSError:
        raise ValueError("Cannot create private audit archive") from None
    return mac.hexdigest()


def verify_archive(config: Path, tenant: str, path: Path, witness: str) -> None:
    """Verify every byte without connecting to the source database."""
    _, key = _configuration(config)
    mac = hmac.new(key, digestmod="sha256")
    header = _header(tenant)
    try:
        with os.fdopen(_private(path), "rb") as stream:
            if stream.read(len(header)) != header:
                raise ValueError("Audit header mismatch")
            mac.update(header)
            for block in iter(lambda: stream.read(65536), b""):
                mac.update(block)
    except OSError:
        raise ValueError("Cannot read private audit archive") from None
    _check(mac.hexdigest(), witness)


def verify_history(store: NativeDirectory, witness: str) -> None:
    """Compare a quiesced database's entire audit history to an independent witness."""
    if isinstance(store, Custody):
        store.require_maintenance()
    with store._cursor() as cur:
        _compare_history(store, cur, witness)


def _compare_history(store: NativeDirectory, cur: Any, witness: str) -> None:
    mac = hmac.new(store._key, digestmod="sha256")
    for line in _history(cur, store.tenant):
        mac.update(line)
    _check(mac.hexdigest(), witness)


def reset_recovery(store: Custody, witness: str) -> None:
    """Contain a restored, isolated database before granting any new access."""
    store.require_maintenance()
    with store._cursor(write=True) as cur:
        _compare_history(store, cur, witness)
        cur.execute("UPDATE sessions SET closed=1 WHERE closed=0")
        cur.execute("UPDATE users SET operator=NULL, role=NULL WHERE role IS NOT NULL")
        cur.execute("UPDATE administrators SET revoked=true WHERE NOT revoked")
        cur.execute("DELETE FROM approvals")
        cur.execute("UPDATE state SET version=version+1")
        cur.execute("""INSERT INTO audit(at,actor,action,target)
                       VALUES(floor(extract(epoch FROM clock_timestamp()))::bigint,
                              'maintenance','recovery_reset','directory')""")
