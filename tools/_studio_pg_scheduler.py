"""Private Studio authority. One trusted login, one scoped batch per database."""

from __future__ import annotations

import re
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timedelta
from typing import Any, Iterator, NamedTuple

from maple.durable.db import Database
from tools._studio_directory import _text
from tools._studio_leases import _LIMIT, _MAX_INT, Busy, _decode, _encode, _owner
from tools._studio_placement import advance

_SCHEMA = f"""
CREATE TABLE maple_scheduler.ledger (
    id boolean PRIMARY KEY DEFAULT true CHECK (id),
    tenant text NOT NULL CHECK (length(tenant) BETWEEN 1 AND 128),
    workspace text NOT NULL CHECK (workspace ~ '^[A-Za-z0-9_-]{{1,100}}$'),
    clock timestamptz NOT NULL DEFAULT clock_timestamp() CHECK (isfinite(clock)),
    execution text CHECK (execution IN ('local','embedded') OR execution ~ '^ssh-[a-f0-9]{{64}}$'),
    CHECK ((execution IS NULL)=(epoch=0)),
    owner text NOT NULL DEFAULT '',
    epoch bigint NOT NULL DEFAULT 0,
    expires timestamptz NOT NULL DEFAULT 'epoch' CHECK (isfinite(expires)),
    revision bigint NOT NULL DEFAULT 0 CHECK (revision>=0),
    snapshot bytea CHECK (octet_length(snapshot)<={_LIMIT}),
    CHECK ((snapshot IS NULL)=(revision=0)),
    CHECK ((epoch=0 AND owner='' AND expires='epoch' AND revision=0)
        OR (epoch>0 AND owner ~ '^[a-f0-9]{{32}}$' AND expires>'epoch')),
    version bigint NOT NULL DEFAULT 0 CHECK (version>=0),
    paused boolean NOT NULL DEFAULT false,
    author text CHECK (author ~ '^[a-f0-9]{{32}}$'),
    deadline timestamptz CHECK (isfinite(deadline)),
    CHECK ((author IS NULL)=(deadline IS NULL))
)
"""


class Paused(RuntimeError):
    """A managed pause prevents fresh admission."""


class _Row(NamedTuple):
    owner: str
    epoch: int
    expires: datetime
    revision: int
    paused: bool
    version: int
    author: str | None
    now: datetime

    def refusal(
        self, owner: str, epoch: int, revision: int, admit: bool
    ) -> RuntimeError | None:
        # Raise only after commit so even rejected launches advance the clock fence.
        if (
            type(epoch) is not int
            or type(revision) is not int
            or self.now >= self.expires
            or (owner, epoch, revision) != (self.owner, self.epoch, self.revision)
        ):
            return RuntimeError("Expired lease, stale epoch or stale revision")
        if admit and self.paused:
            return Paused("Scheduler admission paused")
        return None


def _wave(data: bytes) -> dict:
    state = _decode(data)
    advance(state, [], {})  # Validate placement without changing the saved reservation.
    return state


def _batch(state: dict) -> tuple[dict, list[tuple]]:
    return state["policy"], [
        (job["id"], job["tenant"], job["skill"], job["value"]) for job in state["jobs"]
    ]


class PgLedger:
    """Thread-safe through a dedicated connection and singleton row lock per operation."""

    def __init__(self, db: Database, tenant: str, workspace: str) -> None:
        if type(workspace) is not str or not re.fullmatch(
            "[A-Za-z0-9_-]{1,100}", workspace
        ):
            raise ValueError("Invalid Studio workspace")
        self._db = db
        self._scope = (_text(tenant), workspace)

        self._execution = "embedded"

    def for_execution(self, binding: str) -> PgLedger:
        """Keep CLI local and pinned transports distinct from embedded controllers."""
        if binding != "local" and not re.fullmatch(r"ssh-[a-f0-9]{64}", binding):
            raise ValueError("Invalid execution binding")
        result = PgLedger(self._db, *self._scope)
        result._execution = binding
        return result

    def install(self) -> None:
        """Provision once. Never recreate missing state in an existing schema."""
        with self._db._transaction() as cur:
            cur.execute(
                "SELECT 1 FROM pg_catalog.pg_namespace WHERE nspname='maple_scheduler'"
            )
            if cur.fetchone() is None:
                cur.execute("CREATE SCHEMA maple_scheduler")
                cur.execute(_SCHEMA)
                cur.execute(
                    "INSERT INTO maple_scheduler.ledger (tenant,workspace) VALUES (%s,%s)",
                    self._scope,
                )
            cur.execute("REVOKE ALL ON SCHEMA maple_scheduler FROM PUBLIC")
            cur.execute("REVOKE ALL ON maple_scheduler.ledger FROM PUBLIC")
            cur.execute(
                "SELECT 1 FROM maple_scheduler.ledger WHERE tenant=%s AND workspace=%s",
                self._scope,
            )
            if cur.fetchone() is None:
                raise ValueError("Scheduler scope mismatch")

    @contextmanager
    def _locked(
        self, *, controller: bool = True
    ) -> Iterator[tuple[Any, _Row, dict | None]]:
        with self._db._transaction() as cur:
            cur.execute(
                "SELECT snapshot,execution FROM maple_scheduler.ledger WHERE tenant=%s AND workspace=%s FOR UPDATE",
                self._scope,
            )
            saved = cur.fetchone()
            if saved is None:
                raise ValueError("Scheduler scope mismatch")
            if controller and saved[1] is not None and saved[1] != self._execution:
                raise ValueError("Execution mode or worker roster changed")
            state = None if saved[0] is None else _wave(saved[0])
            # Sample once after lock acquisition and validation. Expiration consumes
            # a control version, even when the arriving vote is then refused.
            cur.execute("""
                WITH tick AS (SELECT clock_timestamp() AS t)
                UPDATE maple_scheduler.ledger SET clock=t,
                    version=version+CASE WHEN deadline<=t THEN 1 ELSE 0 END,
                    author=CASE WHEN deadline>t THEN author END,
                    deadline=CASE WHEN deadline>t THEN deadline END
                FROM tick WHERE id AND clock<=t
                RETURNING owner,epoch,expires,revision,paused,version,author,clock
            """)
            row = cur.fetchone()
            if row is None:
                raise RuntimeError("Ledger clock moved backwards")
            yield cur, _Row(*row), state

    def read(self) -> tuple[int, dict | None]:
        """Return the committed revision and detached wave."""
        with self._locked() as (_, row, state):
            return row.revision, state

    def acquire(self, owner: str, ttl: int) -> int:
        """Renew ownership or issue a fresh epoch after expiration."""
        _owner(owner)
        if type(ttl) is not int or not 1 <= ttl <= 60:
            raise ValueError("TTL must be 1–60 seconds")
        with self._locked() as (cur, row, _):
            expired = row.now >= row.expires
            if expired or owner == row.owner:
                epoch = row.epoch + int(expired)
                if epoch > _MAX_INT:
                    raise RuntimeError("Epoch exhausted")
                cur.execute(
                    "UPDATE maple_scheduler.ledger SET execution=%s,owner=%s,epoch=%s,expires=%s WHERE id",
                    (self._execution, owner, epoch, row.now + timedelta(seconds=ttl)),
                )
                return epoch
        raise Busy("Ledger busy")

    def authorize(self, owner: str, epoch: int, revision: int) -> None:
        """Fence queued work immediately before dispatch."""
        _owner(owner)
        with self._locked() as (_, row, _):
            refusal = row.refusal(owner, epoch, revision, True)
        if refusal:
            raise refusal

    def write(self, owner: str, epoch: int, revision: int, state: dict) -> int:
        """Commit a wave for the current lease, preserving the original batch."""
        _owner(owner)
        if (
            type(epoch) is not int
            or not 1 <= epoch <= _MAX_INT
            or type(revision) is not int
            or not 0 <= revision < _MAX_INT
        ):
            raise ValueError("Invalid epoch or revision")
        data = _encode(state)
        wave = _wave(data)
        running = any(j["status"] == "running" for j in wave["jobs"])
        with self._locked() as (cur, row, saved):
            refusal = row.refusal(owner, epoch, revision, running)
            if refusal is None:
                if saved is not None and _batch(saved) != _batch(wave):
                    raise ValueError("Batch does not match this ledger")
                cur.execute(
                    "UPDATE maple_scheduler.ledger SET revision=revision+1,snapshot=%s WHERE id",
                    (data,),
                )
                return revision + 1
        raise refusal

    def report(self) -> dict:
        """Expose only counts and admission state to Studio."""
        with self._locked(controller=False) as (_, row, state):
            counts = Counter(j["status"] for j in state["jobs"]) if state else Counter()
            pending = ("resume" if row.paused else "pause") if row.author else None
            return dict(
                version=row.version,
                paused=row.paused,
                pending=pending,
                revision=row.revision,
                quarantined=len(state["quarantine"]) if state else 0,
                **{k: counts[k] for k in ("queued", "running", "done", "failed")},
            )

    def command(self, access: str, member: str, body: dict) -> None:
        """Apply one versioned action from a server-authenticated managed member."""
        if (
            type(member) is not str
            or not re.fullmatch("[a-f0-9]{32}", member)
            or type(body) is not dict
            or body.keys() != {"op", "version"}
            or type(body["version"]) is not int
        ):
            raise ValueError("Invalid scheduler action")
        op = body["op"]
        with self._locked(controller=False) as (cur, row, _):
            if row.version == body["version"]:
                if access == "author" and op == "pool_request" and row.author is None:
                    cur.execute(
                        """UPDATE maple_scheduler.ledger SET author=%s,
                        deadline=clock+interval '120 seconds',version=version+1 WHERE id""",
                        (member,),
                    )
                    return
                if (
                    access == "reviewer"
                    and op in ("pool_approve", "pool_reject")
                    and row.author is not None
                    and member != row.author
                ):
                    cur.execute(
                        """UPDATE maple_scheduler.ledger SET paused=%s,
                        author=NULL,deadline=NULL,version=version+1 WHERE id""",
                        (not row.paused if op == "pool_approve" else row.paused,),
                    )
                    return
        raise ValueError("Stale or unauthorized scheduler action")
