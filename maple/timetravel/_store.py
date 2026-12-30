# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Append-only index for the private synthetic PostgreSQL lab (ADR 265).

One snapshot per read checks all ancestors in order, with at most 33 rows.
Digests detect damaged evidence. The local database owner remains trusted.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Any, Dict
from uuid import UUID, uuid4

from maple.durable import Database

_Record = Dict[str, Any]

_SCHEMA = """
CREATE SCHEMA IF NOT EXISTS travel_v1;
REVOKE ALL ON SCHEMA travel_v1 FROM PUBLIC;
CREATE TABLE IF NOT EXISTS travel_v1.runs (
    tenant text NOT NULL CHECK (tenant IN ('red','blue')),
    slot smallint NOT NULL CHECK (slot BETWEEN 0 AND 32),
    run_id uuid NOT NULL,
    parent_id uuid,
    fork_index smallint CHECK (fork_index BETWEEN 0 AND 2),
    request_id uuid,
    changes_hash text CHECK (changes_hash ~ '^[0-9a-f]{64}$'),
    evidence jsonb NOT NULL CHECK (jsonb_typeof(evidence) = 'object'
        AND octet_length(evidence::text) <= 16384),
    digest text NOT NULL CHECK (digest ~ '^[0-9a-f]{64}$'),
    PRIMARY KEY (tenant, slot),
    UNIQUE (tenant, run_id),
    UNIQUE (tenant, request_id),
    FOREIGN KEY (tenant, parent_id) REFERENCES travel_v1.runs(tenant, run_id),
    CHECK (parent_id <> run_id),
    CHECK ((slot = 0 AND parent_id IS NULL AND fork_index IS NULL
            AND request_id IS NULL AND changes_hash IS NULL)
        OR (slot > 0 AND parent_id IS NOT NULL AND fork_index IS NOT NULL
            AND request_id IS NOT NULL AND changes_hash IS NOT NULL))
);
CREATE OR REPLACE FUNCTION travel_v1.immutable() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'IMMUTABLE_HISTORY';
END $$;
CREATE OR REPLACE TRIGGER immutable BEFORE UPDATE OR DELETE OR TRUNCATE
    ON travel_v1.runs FOR EACH STATEMENT EXECUTE FUNCTION travel_v1.immutable();
"""


class JournalConflict(RuntimeError):
    """An intent conflicts with the current revision, request or branch limit."""


def _uuid(value: str) -> str:
    if type(value) is not str or len(value) != 36 or str(UUID(value)) != value:
        raise ValueError("Expected a canonical lowercase UUID")
    return value


def _hash(value: object) -> str:
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(data.encode("ascii")).hexdigest()


def _edits(changes: _Record) -> _Record:
    # Freeze bounded primitives before checking retry identity, even on cache hits.
    if type(changes) is not dict or not 1 <= len(changes) <= 4:
        raise ValueError("Expected one to four changes")
    edits = changes.copy()
    for key, value in edits.items():
        if type(key) is not str or key not in ("agent", "model", "budget", "days"):
            raise ValueError("Invalid setting")
        if key in ("budget", "days"):
            if type(value) is not int or not 1 <= value <= 10000:
                raise ValueError("Expected a bounded integer")
        elif type(value) is not str or len(value) > 8:
            raise ValueError("Expected a bounded name")
    return edits


def _record(
    uid: str,
    frames: list[_Record],
    settings: _Record,
    source: _Record | None,
    index: int | None,
) -> _Record:
    from ._scenario import DEFAULTS, validate

    validate(frames, settings)
    if source is None:
        if (
            settings != DEFAULTS
            or index is not None
            or any(
                frame["state"][name] != settings[name]
                for frame in frames[:2]
                for name in ("budget", "days")
            )
        ):
            raise ValueError("Expected a recorded fixture")
    elif index is None or frames[: index + 1] != source["frames"][: index + 1]:
        raise ValueError("Changed retained evidence")
    return dict(
        id=uid,
        parent=source["id"] if source else None,
        fork=index,
        frames=frames,
        settings=settings,
        review="required" if source else "recorded",
    )


@dataclass(frozen=True)
class Journal:
    """Thread-safe tenant handle. Each call opens its own private connection."""

    db: Database
    tenant: str

    def __post_init__(self) -> None:
        if (
            type(self.db) is not Database
            or type(self.db.user) is not str
            or type(self.db.database) is not str
            or type(self.db.unix_sock) is not str
            or self.db.user != "owner"
            or self.db.database != "maple_time_travel"
            or self.db.host is not None
            or not self.db.unix_sock
            or type(self.tenant) is not str
            or self.tenant not in ("red", "blue")
        ):
            raise ValueError("Expected a private time-travel lab and tenant")
        # Database.connect checks socket type, absolute path, owner and permissions.

    def install(self) -> None:
        """Initialize the dedicated schema once, including concurrent startup."""
        with self.db._transaction() as cur:
            cur.execute("SELECT pg_advisory_xact_lock(265,0)")
            cur.execute(_SCHEMA)

    def _snapshot(
        self, cur: Any, *, writing: bool = False
    ) -> tuple[dict[str, _Record], dict[str, tuple[str, _Record]]]:
        if writing:
            # Separate statement so the snapshot sees the previous writer's commit.
            cur.execute(
                "SELECT pg_advisory_xact_lock(265,%s::integer)",
                (1 if self.tenant == "red" else 2,),
            )
        cur.execute(
            """
            SELECT slot, run_id::text, parent_id::text, fork_index,
                   request_id::text, changes_hash, evidence, digest
              FROM travel_v1.runs WHERE tenant=%s ORDER BY slot
        """,
            (self.tenant,),
        )
        runs: dict[str, _Record] = {}
        retries: dict[str, tuple[str, _Record]] = {}
        for slot, uid, parent, index, key, edits, data, digest in cur.fetchall():
            try:
                source = runs[parent] if slot else None
                if slot != len(runs) or set(data) != {"frames", "settings"}:
                    raise ValueError("Incomplete evidence")
                run = _record(uid, data["frames"], data["settings"], source, index)
                expected = _hash(
                    [self.tenant, slot, source and source["digest"], key, edits, run]
                )
                if digest != expected:
                    raise ValueError("Digest mismatch")
            except (KeyError, TypeError, ValueError) as exc:
                raise RuntimeError("Invalid historical evidence") from exc
            run["digest"] = digest
            runs[uid] = run
            if key:
                retries[key] = (edits, run)
        return runs, retries

    def _append(
        self,
        cur: Any,
        slot: int,
        run: _Record,
        parent_digest: str | None = None,
        key: str | None = None,
        edits: str | None = None,
    ) -> _Record:
        evidence = json.dumps(dict(frames=run["frames"], settings=run["settings"]))
        if len(evidence) > 16384:
            raise ValueError("Evidence too large")
        # Bind the digest and return value to the same detached payload sent to SQL.
        run.update(json.loads(evidence))
        run["digest"] = _hash([self.tenant, slot, parent_digest, key, edits, run])
        cur.execute(
            """
            INSERT INTO travel_v1.runs
              (tenant,slot,run_id,parent_id,fork_index,request_id,changes_hash,evidence,digest)
              VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """,
            (
                self.tenant,
                slot,
                run["id"],
                run["parent"],
                run["fork"],
                key,
                edits,
                evidence,
                run["digest"],
            ),
        )
        return run

    def capture(self, run_id: str, frames: list[_Record], settings: _Record) -> _Record:
        """Index the trusted adapter's completed fixture. Exact repeats are safe."""
        with self.db._transaction() as cur:
            runs, _ = self._snapshot(cur, writing=True)
            run = _record(_uuid(run_id), frames, settings, None, None)
            if runs:
                original = next(iter(runs.values()))
                if dict(run, digest=original["digest"]) != original:
                    raise JournalConflict("Different original already recorded")
                return original
            return self._append(cur, 0, run)

    def history(self) -> list[_Record]:
        """Return a detached, validated snapshot in commit order."""
        with self.db._transaction() as cur:
            runs, _ = self._snapshot(cur)
            return list(runs.values())

    def get(self, run_id: str) -> _Record:
        """Look up one immutable record within this tenant."""
        uid = _uuid(run_id)
        with self.db._transaction() as cur:
            runs, _ = self._snapshot(cur)
            return runs[uid]

    def replay(self, run_id: str, index: int) -> _Record:
        """Return stored evidence only. Never dispatch any workflow step."""
        if type(index) is not int or not 0 <= index <= 3:
            raise ValueError("Expected checkpoint 0 through 3")
        frame: _Record = self.get(run_id)["frames"][index]
        return frame

    def branch(
        self, parent_id: str, digest: str, index: int, changes: _Record, request_id: str
    ) -> _Record:
        """Atomically bind a request to a parent revision and one offline suffix."""
        from ._scenario import fork

        if type(index) is not int or not 0 <= index <= 2:
            raise ValueError("Expected checkpoint 0 through 2")
        if type(digest) is not str or not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError("Invalid digest")
        with self.db._transaction() as cur:
            runs, retries = self._snapshot(cur, writing=True)
            source = runs[_uuid(parent_id)]
            if digest != source["digest"]:
                raise JournalConflict("Stale revision")
            key = _uuid(request_id)
            edits = _edits(changes)
            fingerprint = _hash(edits)
            if key in retries:
                prior, run = retries[key]
                if (prior, run["parent"], run["fork"]) != (
                    fingerprint,
                    parent_id,
                    index,
                ):
                    raise JournalConflict("Conflicting request")
                return run
            if len(runs) >= 33:
                raise JournalConflict("Branch capacity reached")
            frames, settings = fork(source["frames"], source["settings"], index, edits)
            branch = _record(str(uuid4()), frames, settings, source, index)
            return self._append(cur, len(runs), branch, digest, key, fingerprint)
