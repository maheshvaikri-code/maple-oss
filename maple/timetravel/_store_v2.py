# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""PostgreSQL workflow evidence journal (ADR 266).

Requests, completions and lifecycle events are append-only. The host authenticates
actors and grants access to a tenant. The database owner is trusted. Digests
detect storage damage, not deliberate rewrites by that owner.
"""

from __future__ import annotations

import hashlib
import json
import re
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Dict, Iterator, List, NamedTuple
from uuid import uuid4

from maple.durable import Database

from ._store import _uuid

_Record = Dict[str, Any]
_MAX_BYTES = 4 * 1024**2

_SCHEMA = """
CREATE SCHEMA IF NOT EXISTS travel_v2;
REVOKE ALL ON SCHEMA travel_v2 FROM PUBLIC;
CREATE TABLE IF NOT EXISTS travel_v2.requests (
    tenant text NOT NULL CHECK (octet_length(tenant) BETWEEN 1 AND 256),
    run_id uuid NOT NULL,
    actor text NOT NULL CHECK (octet_length(actor) BETWEEN 1 AND 256),
    key_hash text NOT NULL CHECK (key_hash ~ '^[0-9a-f]{64}$'),
    intent_hash text NOT NULL CHECK (intent_hash ~ '^[0-9a-f]{64}$'),
    parent_id uuid,
    parent_digest text,
    created bigint NOT NULL DEFAULT floor(extract(epoch FROM clock_timestamp())),
    PRIMARY KEY (tenant, run_id),
    UNIQUE (tenant, key_hash),
    CHECK ((parent_id IS NULL) = (parent_digest IS NULL)
           AND parent_id IS DISTINCT FROM run_id)
);
CREATE TABLE IF NOT EXISTS travel_v2.runs (
    tenant text NOT NULL,
    run_id uuid NOT NULL,
    payload text NOT NULL CHECK (octet_length(payload) <= 4194304
                                 AND json_typeof(payload::json) = 'object'),
    digest text NOT NULL CHECK (digest ~ '^[0-9a-f]{64}$'),
    PRIMARY KEY (tenant, run_id),
    FOREIGN KEY (tenant, run_id) REFERENCES travel_v2.requests,
    UNIQUE (tenant, run_id, digest)
);
DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint
        WHERE conrelid='travel_v2.requests'::regclass
          AND conname='parent_revision') THEN
        ALTER TABLE travel_v2.requests ADD CONSTRAINT parent_revision
            FOREIGN KEY (tenant, parent_id, parent_digest) REFERENCES travel_v2.runs
            (tenant, run_id, digest);
    END IF;
END $$;
CREATE TABLE IF NOT EXISTS travel_v2.events (
    sequence bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant text NOT NULL,
    run_id uuid NOT NULL,
    actor text NOT NULL CHECK (octet_length(actor) BETWEEN 1 AND 256),
    action text NOT NULL CHECK (action IN
        ('reserve','finish','archive','restore','hold','release','sweep')),
    created bigint NOT NULL DEFAULT floor(extract(epoch FROM clock_timestamp())),
    archived boolean NOT NULL,
    held boolean NOT NULL,
    FOREIGN KEY (tenant,run_id) REFERENCES travel_v2.requests
);
CREATE INDEX IF NOT EXISTS latest ON travel_v2.events(tenant,run_id,sequence DESC);
CREATE INDEX IF NOT EXISTS chronology ON travel_v2.events(tenant,sequence);
CREATE OR REPLACE FUNCTION travel_v2.immutable() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'IMMUTABLE_HISTORY';
END $$;
CREATE OR REPLACE TRIGGER immutable BEFORE UPDATE OR DELETE OR TRUNCATE
    ON travel_v2.requests FOR EACH STATEMENT EXECUTE FUNCTION travel_v2.immutable();
CREATE OR REPLACE TRIGGER immutable BEFORE UPDATE OR DELETE OR TRUNCATE
    ON travel_v2.runs FOR EACH STATEMENT EXECUTE FUNCTION travel_v2.immutable();
CREATE OR REPLACE TRIGGER immutable BEFORE UPDATE OR DELETE OR TRUNCATE
    ON travel_v2.events FOR EACH STATEMENT EXECUTE FUNCTION travel_v2.immutable();
CREATE OR REPLACE VIEW travel_v2.history AS
SELECT q.tenant, q.run_id, q.actor, q.key_hash, q.intent_hash, q.parent_id,
       q.parent_digest, q.created, r.digest, r.payload, e.archived, e.held
FROM travel_v2.requests q LEFT JOIN travel_v2.runs r USING (tenant,run_id)
JOIN LATERAL (SELECT archived,held FROM travel_v2.events
    WHERE tenant=q.tenant AND run_id=q.run_id ORDER BY sequence DESC LIMIT 1) e ON true;
"""

_SUMMARY = """
SELECT run_id::text,actor,parent_id::text,parent_digest,created,digest,held
FROM travel_v2.history WHERE tenant=%s AND archived=%s
"""
_DETAIL = """
SELECT run_id::text,actor,parent_id::text,parent_digest,created,digest,held,
       archived,key_hash,intent_hash,payload
FROM travel_v2.history WHERE tenant=%s AND """


def _label(value: str) -> str:
    if (
        type(value) is not str
        or not 1 <= len(value) <= 256
        or value != value.strip()
        or not value.isprintable()
        or len(value.encode()) > 256
    ):
        raise ValueError("Expected a printable identifier of 1–256 UTF-8 bytes")
    return value


def _flag(value: bool) -> bool:
    if type(value) is not bool:
        raise ValueError("Expected a boolean")
    return value


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _json(value: _Record, *, sort: bool = False) -> str:
    # Cap expansion before dumps, including shared subgraphs and cycles.
    remaining = _MAX_BYTES

    def validate(item: Any, depth: int) -> None:
        nonlocal remaining
        remaining -= 1 + (len(item) if type(item) is str else 0)
        if remaining < 0:
            raise ValueError("JSON exceeds 4 MiB")
        if depth > 64:
            raise ValueError("Excessive JSON nesting")
        if type(item) is dict:
            for key, child in item.items():
                if type(key) is not str:
                    raise ValueError("Expected JSON string keys")
                remaining -= len(key)
                validate(child, depth + 1)
        elif type(item) is list:
            for child in item:
                validate(child, depth + 1)
        elif item is not None and type(item) not in (str, bool, int, float):
            raise ValueError("Expected JSON values")

    if type(value) is not dict:
        raise ValueError("Expected a JSON object")
    validate(value, 0)
    data = json.dumps(
        value,
        separators=(",", ":"),
        ensure_ascii=False,
        sort_keys=sort,
        allow_nan=False,
    )
    if len(data.encode()) > _MAX_BYTES:
        raise ValueError("JSON exceeds 4 MiB")
    return data


class _Entry(NamedTuple):
    uid: str
    actor: str
    parent: str | None
    revision: str | None
    created: int
    digest: str | None
    held: bool
    archived: bool
    key: str
    intent: str
    payload: str | None


def _summary(tenant: str, row: Any) -> _Record:
    uid, actor, parent, revision, created, digest, held = row[:7]
    return dict(
        tenant=tenant,
        id=uid,
        actor=actor,
        parent=parent,
        parentDigest=revision,
        created=created,
        digest=digest,
        pending=digest is None,
        held=held,
    )


def _record(tenant: str, row: _Entry, data: str | None = None) -> _Record:
    record = _summary(tenant, row)
    del record["pending"], record["held"]
    saved = record.pop("digest")
    key, intent, payload = row[8:]
    raw = data if data is not None else payload
    if raw is None:
        raise RuntimeError("Request is pending")
    record["digest"] = _hash(
        _json(dict(record, key=key, intent=intent, body=_hash(raw)), sort=True)
    )
    if data is None and saved != record["digest"]:
        raise RuntimeError("Evidence integrity check failed")
    record["payload"] = json.loads(raw)
    return record


@dataclass(frozen=True)
class Store:
    """Thread-safe tenant handle. One bounded connection per operation."""

    db: Database
    tenant: str
    actor: str

    def __post_init__(self) -> None:
        if type(self.db) is not Database:
            raise ValueError("Expected a durable Database")
        _label(self.tenant)
        _label(self.actor)

    def install(self) -> None:
        with self.db._transaction() as cur:
            cur.execute("SELECT pg_advisory_xact_lock(266,0)")
            cur.execute(_SCHEMA)

    @contextmanager
    def _write(self) -> Iterator[Any]:
        # Linearize tenant writes before taking a snapshot. A reservation
        # authorizes its child even if the parent is later archived.
        with self.db._transaction() as cur:
            cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
            cur.execute(
                "SELECT pg_advisory_xact_lock(267,hashtext(%s))", (self.tenant,)
            )
            yield cur

    def _event(
        self,
        cur: Any,
        uid: str,
        action: str,
        archived: bool = False,
        held: bool = False,
    ) -> None:
        cur.execute(
            """
            INSERT INTO travel_v2.events(tenant,run_id,actor,action,archived,held)
            VALUES (%s,%s,%s,%s,%s,%s)
        """,
            (self.tenant, uid, self.actor, action, archived, held),
        )

    def _read(self, cur: Any, uid: str) -> _Entry:
        cur.execute(_DETAIL + "run_id=%s", (self.tenant, _uuid(uid)))
        row = cur.fetchone()
        if not row:
            raise LookupError("Unknown run")
        return _Entry(*row)

    def reserve(
        self,
        key: str,
        intent: _Record,
        parent: str | None = None,
        digest: str | None = None,
    ) -> tuple[str, _Record | None]:
        fingerprint = _hash(_json(intent, sort=True))
        token = _hash(_label(key))
        if parent is None:
            if digest is not None:
                raise ValueError("Unexpected parent digest")
        elif type(digest) is not str or not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError("Expected parent digest")
        with self._write() as cur:
            if parent is not None:
                source = self._read(cur, parent)
                if source.archived or _record(self.tenant, source)["digest"] != digest:
                    raise RuntimeError("Inactive or stale parent")
            cur.execute(_DETAIL + "key_hash=%s", (self.tenant, token))
            if result := cur.fetchone():
                prior = _Entry(*result)
                if prior.archived or (
                    prior.actor,
                    prior.parent,
                    prior.revision,
                    prior.intent,
                ) != (
                    self.actor,
                    parent,
                    digest,
                    fingerprint,
                ):
                    raise RuntimeError("Inactive or conflicting request")
                return prior.uid, _record(self.tenant, prior)
            uid = str(uuid4())
            cur.execute(
                """
                INSERT INTO travel_v2.requests
                    (tenant,run_id,actor,key_hash,intent_hash,parent_id,parent_digest)
                VALUES (%s,%s,%s,%s,%s,%s,%s)
            """,
                (self.tenant, uid, self.actor, token, fingerprint, parent, digest),
            )
            self._event(cur, uid, "reserve")
            return uid, None

    def finish(self, uid: str, payload: _Record) -> _Record:
        raw = _json(payload)
        with self._write() as cur:
            row = self._read(cur, uid)
            if row.actor != self.actor or row.digest is not None:
                raise RuntimeError("No matching pending request")
            record = _record(self.tenant, row, raw)
            cur.execute(
                """
                INSERT INTO travel_v2.runs (tenant,run_id,payload,digest)
                VALUES (%s,%s,%s,%s)
            """,
                (self.tenant, uid, raw, record["digest"]),
            )
            self._event(cur, uid, "finish")
            return record

    def get(self, uid: str, *, archived: bool = False) -> _Record:
        with self.db._transaction() as cur:
            row = self._read(cur, uid)
            if row.archived != _flag(archived):
                raise LookupError("Unknown run")
            return _record(self.tenant, row)

    def lookup(self, key: str, *, archived: bool = False) -> _Record:
        with self.db._transaction() as cur:
            cur.execute(
                _SUMMARY + " AND key_hash=%s",
                (self.tenant, _flag(archived), _hash(_label(key))),
            )
            row = cur.fetchone()
            if not row:
                raise LookupError("Unknown request")
            return _summary(self.tenant, row)

    def list(self, *, archived: bool = False) -> List[_Record]:
        with self.db._transaction() as cur:
            cur.execute(
                _SUMMARY + " ORDER BY created,run_id", (self.tenant, _flag(archived))
            )
            return [_summary(self.tenant, row) for row in cur.fetchall()]

    def _change(self, uid: str, action: str) -> None:
        with self._write() as cur:
            row = self._read(cur, uid)
            _record(self.tenant, row)
            held, archived = row.held, row.archived
            if action == "archive" and held:
                raise RuntimeError("Run is on hold")
            if action in ("archive", "restore"):
                if archived == (action == "archive"):
                    raise RuntimeError("Invalid archive transition")
                archived = not archived
            else:
                held = action == "hold"
            self._event(cur, uid, action, archived, held)

    def archive(self, uid: str) -> None:
        self._change(uid, "archive")

    def restore(self, uid: str) -> None:
        self._change(uid, "restore")

    def hold(self, uid: str, enabled: bool) -> None:
        self._change(uid, "hold" if _flag(enabled) else "release")

    def sweep(self, days: int) -> List[str]:
        if type(days) is not int or not 0 <= days <= 2**31 - 1:
            raise ValueError("Expected a nonnegative 32-bit age in days")
        with self._write() as cur:
            cur.execute(
                """
                INSERT INTO travel_v2.events(tenant,run_id,actor,action,archived,held)
                SELECT tenant,run_id,%s,'sweep',true,false FROM travel_v2.history
                WHERE tenant=%s AND NOT archived AND NOT held AND digest IS NOT NULL
                  AND created <= floor(extract(epoch FROM statement_timestamp()))
                                 - %s::bigint * 86400
                ORDER BY created,run_id RETURNING run_id::text
            """,
                (self.actor, self.tenant, days),
            )
            return [row[0] for row in cur.fetchall()]

    def audit(self) -> List[_Record]:
        with self.db._transaction() as cur:
            cur.execute(
                """
                SELECT run_id::text,actor,action,created FROM travel_v2.events
                WHERE tenant=%s ORDER BY sequence
            """,
                (self.tenant,),
            )
            return [
                dict(id=uid, actor=actor, action=action, created=created)
                for uid, actor, action, created in cur.fetchall()
            ]
