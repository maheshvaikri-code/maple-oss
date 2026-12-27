"""Private PostgreSQL authority for a trusted gateway and repeatable Studio jobs."""

from __future__ import annotations

import hashlib
import json
import re
import secrets
from contextlib import contextmanager
from datetime import datetime, timedelta
from typing import Any, Iterator, NamedTuple

from maple.durable.db import Database
from tools._studio_leases import _MAX_INT, Busy, _decode, _encode, _owner
from tools._studio_pg_scheduler import Paused
from tools._studio_placement import _name, initial

_BATCHES = 128
_SCHEMA = """
CREATE SCHEMA maple_lifecycle;
REVOKE ALL ON SCHEMA maple_lifecycle FROM PUBLIC;
CREATE TABLE maple_lifecycle.credentials (
    digest bytea PRIMARY KEY CHECK(octet_length(digest)=32)
);
CREATE TABLE maple_lifecycle.ledger (
    id boolean PRIMARY KEY DEFAULT true CHECK(id),
    tenant text NOT NULL CHECK(tenant ~ '^[a-z][a-z0-9_]{0,23}$'),
    workspace text NOT NULL CHECK(workspace ~ '^[A-Za-z0-9_-]{1,100}$'),
    policy bytea NOT NULL CHECK(octet_length(policy)<=262144),
    binding text NOT NULL CHECK(binding IN ('local','embedded') OR binding ~ '^ssh-[a-f0-9]{64}$'),
    active bytea NOT NULL REFERENCES maple_lifecycle.credentials,
    staged bytea REFERENCES maple_lifecycle.credentials CHECK(staged<>active),
    generation bigint NOT NULL DEFAULT 1 CHECK(generation>0),
    revoked boolean NOT NULL DEFAULT false,
    clock timestamptz NOT NULL DEFAULT clock_timestamp() CHECK(isfinite(clock)),
    owner text CHECK(owner ~ '^[a-f0-9]{32}$'),
    epoch bigint NOT NULL DEFAULT 0 CHECK(epoch>=0),
    expires timestamptz NOT NULL DEFAULT 'epoch' CHECK(isfinite(expires)),
    CHECK((epoch=0)=(owner IS NULL)),
    version bigint NOT NULL DEFAULT 0 CHECK(version>=0),
    paused boolean NOT NULL DEFAULT false,
    pending text CHECK(pending IN ('pause','resume','rotate','revoke')),
    author text CHECK(author ~ '^[a-f0-9]{32}$'),
    deadline timestamptz CHECK(isfinite(deadline)),
    CHECK((pending IS NULL)=(author IS NULL) AND (pending IS NULL)=(deadline IS NULL))
);
CREATE TABLE maple_lifecycle.events (
    version bigint PRIMARY KEY CHECK(version>0),
    action text NOT NULL,
    actor text NOT NULL,
    recorded timestamptz NOT NULL
);
CREATE TABLE maple_lifecycle.batches (
    batch text PRIMARY KEY CHECK(batch ~ '^[A-Za-z0-9_-]{1,100}$'),
    digest bytea NOT NULL CHECK(octet_length(digest)=32)
);
CREATE TABLE maple_lifecycle.jobs (
    seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    batch text NOT NULL REFERENCES maple_lifecycle.batches,
    id text NOT NULL CHECK(id ~ '^[a-z][a-z0-9_]{0,23}$'),
    skill text NOT NULL CHECK(skill IN ('square','double')),
    value integer NOT NULL CHECK(value BETWEEN 0 AND 999),
    status text NOT NULL DEFAULT 'queued' CHECK(status IN ('queued','running','done','failed')),
    host text CHECK(host ~ '^[a-z][a-z0-9_]{0,23}$'),
    attempt bigint NOT NULL DEFAULT 0 CHECK(attempt>=0),
    losses integer NOT NULL DEFAULT 0 CHECK(losses BETWEEN 0 AND 3 AND losses<=attempt),
    CHECK(status='queued' OR (attempt>0 AND host IS NOT NULL)),
    UNIQUE(batch,id)
);
CREATE UNIQUE INDEX running_hosts ON maple_lifecycle.jobs(host) WHERE status='running';
CREATE INDEX waiting_jobs ON maple_lifecycle.jobs(skill,seq) WHERE status='queued';
REVOKE ALL ON ALL TABLES IN SCHEMA maple_lifecycle FROM PUBLIC
"""


def _key(value: str) -> None:
    if type(value) is not str or not re.fullmatch("[A-Za-z0-9_-]{1,100}", value):
        raise ValueError("Invalid workspace or batch key")


def _credential(token: str) -> bytes:
    if type(token) is not str or not re.fullmatch("[a-f0-9]{64}", token):
        raise ValueError("Invalid controller credential")
    return hashlib.sha256(token.encode()).digest()


def _binding(binding: str) -> None:
    if type(binding) is not str or not re.fullmatch(
        "local|embedded|ssh-[a-f0-9]{64}", binding
    ):
        raise ValueError("Invalid execution binding")


def _policy(policy: dict, tenant: str) -> dict:
    checked: dict = initial(policy, [])["policy"]
    if checked["quotas"].keys() != {tenant} or any(
        h["slots"] != 1 for h in checked["hosts"].values()
    ):
        raise ValueError("Expected a scoped single-slot pool")
    return checked


class _State(NamedTuple):
    policy: dict
    binding: str
    active: bytes
    staged: bytes | None
    generation: int
    revoked: bool
    now: datetime
    owner: str | None
    epoch: int
    expires: datetime
    version: int
    paused: bool
    pending: str | None
    author: str | None
    deadline: datetime | None

    @property
    def live(self) -> bool:
        return not self.revoked and self.now < self.expires


def _event(cur: Any, action: str, actor: str) -> None:
    cur.execute(
        """
        WITH changed AS (
            UPDATE maple_lifecycle.ledger SET version=version+1 WHERE id RETURNING version,clock
        )
        INSERT INTO maple_lifecycle.events SELECT version,%s,%s,clock FROM changed
    """,
        (action, actor),
    )


def _clear(cur: Any) -> None:
    cur.execute(
        "UPDATE maple_lifecycle.ledger SET pending=NULL,author=NULL,deadline=NULL WHERE id"
    )


# An abandoned reservation and a reported failure cost the same retry.
_LOSS = """UPDATE maple_lifecycle.jobs SET losses=losses+1,
    status=CASE WHEN losses+1 >= %s THEN 'failed' ELSE 'queued' END
    WHERE status='running'"""


class Life:
    """Thread-safe via one transaction and one authority lock per operation.

    Trusted gateway supplies authenticated identities and fresh random tokens.
    No worker I/O takes place under lock. All timestamps come from PostgreSQL.
    """

    def __init__(self, db: Database, tenant: str, workspace: str) -> None:
        _name(tenant)
        _key(workspace)
        self._db = db
        self._scope = (tenant, workspace)

    def install(self, policy: dict, binding: str, token: str) -> None:
        """Install once, refusing existing or partial deployments."""
        data = _encode(_policy(policy, self._scope[0]))
        _binding(binding)
        digest = _credential(token)
        with self._db._transaction() as cur:
            cur.execute(
                "SELECT 1 FROM pg_catalog.pg_namespace WHERE nspname='maple_lifecycle'"
            )
            if cur.fetchone():
                raise ValueError("Lifecycle schema already exists")
            cur.execute(_SCHEMA)
            cur.execute(
                "INSERT INTO maple_lifecycle.credentials VALUES (%s)", (digest,)
            )
            cur.execute(
                """INSERT INTO maple_lifecycle.ledger (tenant,workspace,policy,binding,active)
                VALUES (%s,%s,%s,%s,%s)""",
                (*self._scope, data, binding, digest),
            )

    @contextmanager
    def _locked(self) -> Iterator[tuple[Any, _State]]:
        with self._db._transaction() as cur:
            cur.execute(
                "SELECT policy FROM maple_lifecycle.ledger WHERE tenant=%s AND workspace=%s FOR UPDATE",
                self._scope,
            )
            saved = cur.fetchone()
            if not saved:
                raise ValueError("Lifecycle scope mismatch")
            policy = _policy(_decode(saved[0]), self._scope[0])
            cur.execute("""
                WITH tick AS (SELECT clock_timestamp() AS t)
                UPDATE maple_lifecycle.ledger SET clock=t FROM tick WHERE id AND clock<=t
                RETURNING binding,active,staged,generation,revoked,clock,owner,epoch,expires,
                    version,paused,pending,author,deadline
            """)
            row = cur.fetchone()
            if not row:
                raise RuntimeError("Authority clock moved backwards")
            state = _State(policy, *row)
            if state.deadline and state.deadline <= state.now:
                _clear(cur)
                _event(cur, f"expire_{state.pending}", "system")
                state = state._replace(
                    version=state.version + 1, pending=None, author=None, deadline=None
                )
            yield cur, state

    def policy(self) -> dict:
        """Read a detached, validated roster for this scope."""
        with self._locked() as (_, state):
            return state.policy

    def stage(self, token: str) -> None:
        """Reserve a never-used credential for a subsequent approved rotation."""
        digest = _credential(token)
        with self._locked() as (cur, state):
            if state.staged is None:
                cur.execute(
                    "INSERT INTO maple_lifecycle.credentials VALUES (%s) ON CONFLICT DO NOTHING RETURNING 1",
                    (digest,),
                )
                if cur.fetchone():
                    cur.execute(
                        "UPDATE maple_lifecycle.ledger SET staged=%s WHERE id",
                        (digest,),
                    )
                    _event(cur, "stage", "operator")
                    return
        raise ValueError("Credential already used or rotation staged")

    def submit(self, batch: str, jobs: list[dict]) -> None:
        """Retain up to 128 ordered batches, accepting exact replays even at the limit."""
        _key(batch)
        if type(jobs) is not list or not 1 <= len(jobs) <= 256:
            raise ValueError("Expected 1–256 jobs")
        with self._locked() as (cur, state):
            records = initial(state.policy, jobs)["jobs"]
            supported = {h["skill"] for h in state.policy["hosts"].values()}
            if any(j["skill"] not in supported for j in records):
                raise ValueError("Unsupported placement")
            data = json.dumps(records, sort_keys=True)
            digest = hashlib.sha256(data.encode()).digest()
            cur.execute(
                "SELECT digest FROM maple_lifecycle.batches WHERE batch=%s", (batch,)
            )
            prior = cur.fetchone()
            if prior:
                if digest != prior[0]:
                    raise ValueError("Changed batch payload")
                return
            cur.execute("SELECT count(*) FROM maple_lifecycle.batches")
            if cur.fetchone()[0] >= _BATCHES:
                raise ValueError("Authority batch limit reached")
            cur.execute(
                "INSERT INTO maple_lifecycle.batches VALUES (%s,%s)", (batch, digest)
            )
            cur.execute(
                """
                INSERT INTO maple_lifecycle.jobs (batch,id,skill,value)
                SELECT %s,j->>'id',j->>'skill',(j->>'value')::integer
                FROM jsonb_array_elements(%s::jsonb) WITH ORDINALITY AS jobs(j,pos) ORDER BY pos
            """,
                (batch, data),
            )

    def acquire(self, owner: str, token: str, binding: str, ttl: int) -> int:
        """Renew a live lease or fence all prior reservations on takeover."""
        _owner(owner)
        _binding(binding)
        digest = _credential(token)
        if type(ttl) is not int or not 1 <= ttl <= 60:
            raise ValueError("Expected 1–60 seconds")
        with self._locked() as (cur, state):
            authorized = (
                secrets.compare_digest(state.active, digest)
                and not state.revoked
                and binding == state.binding
            )
            if authorized and (not state.live or state.owner == owner):
                epoch = state.epoch + int(not state.live)
                if epoch > _MAX_INT:
                    raise RuntimeError("Epoch exhausted")
                if not state.live:
                    cur.execute(_LOSS, (state.policy["attempts"],))
                cur.execute(
                    "UPDATE maple_lifecycle.ledger SET owner=%s,epoch=%s,expires=%s WHERE id",
                    (owner, epoch, state.now + timedelta(seconds=ttl)),
                )
                return epoch
        if authorized:
            raise Busy("Controller busy")
        raise ValueError("Controller access denied")

    @contextmanager
    def _leader(
        self, owner: str, epoch: int, *, admit: bool
    ) -> Iterator[tuple[Any, _State]]:
        _owner(owner)
        # Commit the clock fence even on refusal, so a backwards clock cannot
        # resurrect a lease already observed as expired.
        with self._locked() as (cur, state):
            if (
                state.live
                and type(epoch) is int
                and (owner, epoch) == (state.owner, state.epoch)
            ):
                if not admit or not state.paused:
                    yield cur, state
                    return
                paused = True
            else:
                paused = False
        if paused:
            raise Paused("Lifecycle admission paused")
        raise RuntimeError("Expired lease or stale controller")

    def renew(self, owner: str, epoch: int, ttl: int) -> None:
        """An expired controller cannot renew into a different epoch."""
        if type(ttl) is not int or not 1 <= ttl <= 60:
            raise ValueError("Expected 1–60 seconds")
        with self._leader(owner, epoch, admit=False) as (cur, state):
            cur.execute(
                "UPDATE maple_lifecycle.ledger SET expires=%s WHERE id",
                (state.now + timedelta(seconds=ttl),),
            )

    def release(self, owner: str, epoch: int) -> None:
        """Yield only a drained, live lease. Crashes must go through expiry."""
        with self._leader(owner, epoch, admit=False) as (cur, _):
            cur.execute(
                "SELECT 1 FROM maple_lifecycle.jobs WHERE status='running' LIMIT 1"
            )
            if cur.fetchone():
                raise RuntimeError("Finish outstanding reservations before withdrawal")
            cur.execute("UPDATE maple_lifecycle.ledger SET expires=clock WHERE id")

    def claim(self, owner: str, epoch: int) -> dict | None:
        """Reserve the earliest eligible job. Attempt is a monotonic reservation number."""
        with self._leader(owner, epoch, admit=True) as (cur, state):
            cur.execute("SELECT host FROM maple_lifecycle.jobs WHERE status='running'")
            used = {r[0] for r in cur.fetchall()}
            if len(used) >= state.policy["quotas"][self._scope[0]]:
                return None
            free = {
                k: h["skill"] for k, h in state.policy["hosts"].items() if k not in used
            }
            if not free:
                return None
            cur.execute(
                """SELECT seq,batch,id,skill,value,host,attempt FROM maple_lifecycle.jobs
                WHERE status='queued' AND skill=ANY(%s::text[]) ORDER BY seq LIMIT 1""",
                (list(set(free.values())),),
            )
            row = cur.fetchone()
            if not row:
                return None
            seq, batch, job, skill, value, previous, attempt = row
            candidates = sorted(k for k in free if free[k] == skill)
            # Spread first attempts even with a quota of one. Walk forward on
            # failure so two bad workers cannot monopolize all three attempts.
            if previous is None:
                host = candidates[(seq - 1) % len(candidates)]
            else:
                host = next((k for k in candidates if k > previous), candidates[0])
            cur.execute(
                "UPDATE maple_lifecycle.jobs SET status='running',host=%s,attempt=attempt+1 WHERE seq=%s",
                (host, seq),
            )
            return dict(
                batch=batch,
                id=job,
                skill=skill,
                value=value,
                host=host,
                attempt=attempt + 1,
            )

    def _reservation(self, owner: str, epoch: int, task: dict, action: str) -> None:
        if type(task) is not dict or task.keys() != {
            "batch",
            "id",
            "skill",
            "value",
            "host",
            "attempt",
        }:
            raise ValueError("Invalid reservation")
        with self._leader(owner, epoch, admit=action == "authorize") as (cur, state):
            cur.execute(
                "SELECT seq,batch,id,skill,value,host,attempt FROM maple_lifecycle.jobs WHERE status='running'"
            )
            for seq, *fields in cur.fetchall():
                actual = dict(
                    zip(("batch", "id", "skill", "value", "host", "attempt"), fields)
                )
                if all(
                    type(task[k]) is type(v) and task[k] == v for k, v in actual.items()
                ):
                    if action == "loss":
                        cur.execute(
                            _LOSS + " AND seq=%s", (state.policy["attempts"], seq)
                        )
                    elif action != "authorize":
                        cur.execute(
                            "UPDATE maple_lifecycle.jobs SET status=%s WHERE seq=%s",
                            (action, seq),
                        )
                    return
        raise ValueError("Reservation mismatch")

    def authorize(self, owner: str, epoch: int, task: dict) -> None:
        """Check an exact open reservation immediately before dispatch."""
        self._reservation(owner, epoch, task, "authorize")

    def defer(self, owner: str, epoch: int, task: dict) -> None:
        """Return unstarted work after paused admission without charging a loss."""
        self._reservation(owner, epoch, task, "queued")

    def finish(self, owner: str, epoch: int, task: dict, ok: bool) -> None:
        """Settle a reservation once, even during a pause."""
        if type(ok) is not bool:
            raise ValueError("Expected a boolean result")
        self._reservation(owner, epoch, task, "done" if ok else "loss")

    def report(self) -> dict:
        """Expose aggregate counts and the 20 latest redacted administrative events."""
        with self._locked() as (cur, state):
            cur.execute(
                "SELECT status,count(*) FROM maple_lifecycle.jobs GROUP BY status"
            )
            counts = dict(cur.fetchall())
            cur.execute(
                """SELECT version,action,floor(extract(epoch FROM recorded)*1000)::bigint
                FROM maple_lifecycle.events ORDER BY version DESC LIMIT 20"""
            )
            return dict(
                version=state.version,
                paused=state.paused,
                revoked=state.revoked,
                staged=state.staged is not None,
                pending=state.pending,
                generation=state.generation,
                epoch=state.epoch,
                live=state.live,
                events=[dict(version=v, action=a, at=t) for v, a, t in cur.fetchall()],
                **{
                    k: counts.get(k, 0) for k in ("queued", "running", "done", "failed")
                },
            )

    def command(self, access: str, member: str, body: dict) -> None:
        """Apply one authenticated proposal or independent decision within 120 seconds."""
        _owner(member)
        if (
            type(body) is not dict
            or body.keys() != {"op", "version"}
            or type(body["version"]) is not int
            or type(body["op"]) is not str
        ):
            raise ValueError("Invalid lifecycle command")
        op = body["op"]
        with self._locked() as (cur, state):
            allowed = {
                "life_pause": not state.paused,
                "life_resume": state.paused,
                "life_revoke": not state.revoked,
                "life_rotate": state.staged is not None,
            }
            if state.version == body["version"]:
                if access == "author" and not state.pending and allowed.get(op):
                    action = op[5:]
                    cur.execute(
                        """UPDATE maple_lifecycle.ledger SET pending=%s,author=%s,
                        deadline=clock+interval '120 seconds' WHERE id""",
                        (action, member),
                    )
                    _event(cur, "request_" + action, member)
                    return
                if (
                    access == "reviewer"
                    and state.pending
                    and member != state.author
                    and op in ("life_approve", "life_reject")
                ):
                    if op == "life_approve":
                        _approve(cur, state.pending)
                    _clear(cur)
                    _event(cur, op[5:] + "_" + state.pending, member)
                    return
        raise ValueError("Stale or unauthorized lifecycle command")


def _approve(cur: Any, action: str) -> None:
    if action == "rotate":
        cur.execute("""UPDATE maple_lifecycle.ledger SET active=staged,staged=NULL,
            generation=generation+1,revoked=false,expires=clock WHERE id""")
    elif action == "revoke":
        cur.execute(
            "UPDATE maple_lifecycle.ledger SET revoked=true,expires=clock WHERE id"
        )
    else:
        cur.execute(
            "UPDATE maple_lifecycle.ledger SET paused=%s WHERE id", (action == "pause",)
        )
