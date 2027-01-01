"""Private lab thread history. Caller holds the Lab lock across admission and commit."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any, Callable
from uuid import UUID

from maple._sqlite_schema import schema
from maple.designer.studio import DesignerError, Studio, _encode
from tools import _studio_graph_engine as engine
from tools._studio_fleet import Fleet

_Row = dict[str, Any]
_Agent = Callable[[str, int], _Row]
COMMANDS = {
    "threads": set(),
    "thread": {"id"},
    "start": {"version", "key", "inputs", "outputs", "bindings"},
    "advance": {"id", "cursor", "approve"},
    "branch": {"id", "cursor", "at", "key"},
}
_MAX_THREADS = 256
_MAX_CURSOR = 512
_MAX_EVENTS = 4096
_MAX_BYTES = 64 * 1024 * 1024
_MAX_BOUNDARY = 1024 * 1024

_SCHEMA = (
    """CREATE TABLE threads(
        id INTEGER PRIMARY KEY, version INTEGER NOT NULL CHECK(version>0),
        parent INTEGER REFERENCES threads(id), origin INTEGER,
        key TEXT NOT NULL UNIQUE, digest TEXT NOT NULL, config TEXT NOT NULL,
        pins TEXT NOT NULL, bytes INTEGER NOT NULL CHECK(bytes>0),
        CHECK((parent IS NULL)=(origin IS NULL)),
        FOREIGN KEY(parent,origin) REFERENCES boundaries(thread,cursor)
    )""",
    """CREATE TABLE boundaries(
        thread INTEGER NOT NULL REFERENCES threads(id),
        cursor INTEGER NOT NULL CHECK(cursor>0),
        event TEXT NOT NULL, checkpoint TEXT NOT NULL,
        bytes INTEGER NOT NULL CHECK(bytes>0),
        PRIMARY KEY(thread,cursor)
    )""",
)


def _digest(row: _Row) -> str:
    return hashlib.sha256(
        json.dumps(row, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()


def _command(body: _Row) -> _Row:
    op = body["op"]
    if body.keys() - {"op"} != COMMANDS[op]:
        raise DesignerError("Check the thread command fields.")
    for field in body.keys() & {"id", "version", "cursor", "at"}:
        if type(body[field]) is not int or not 1 <= body[field] < 2**53:
            raise DesignerError("Choose a valid thread, version and checkpoint.")
    if "key" in body:
        key = body["key"]
        if type(key) is not str or len(key) != 36 or str(UUID(key)) != key:
            raise DesignerError("Use a new UUID for this request.")
    if "approve" in body and type(body["approve"]) is not bool:
        raise DesignerError("Choose a synthetic decision.")
    data = _encode(body)
    if len(data.encode()) > 512 * 1024:
        raise DesignerError("Request exceeds 512 KiB.")
    result = json.loads(data)
    if result != body:
        raise DesignerError("Use JSON arrays and string keys.")
    return dict(result)


def _summary(row: sqlite3.Row) -> _Row:
    event = json.loads(row["event"])
    return dict(
        id=row["id"],
        version=row["version"],
        parent=row["parent"],
        cursor=row["cursor"],
        status=event["status"],
        next=event["next"],
    )


def _head(db: sqlite3.Connection, ident: int) -> sqlite3.Row:
    row = db.execute(
        """SELECT t.id,t.version,t.parent,t.config,t.pins,b.cursor,b.event,b.checkpoint
           FROM threads t JOIN boundaries b ON t.id=b.thread
           WHERE t.id=? ORDER BY b.cursor DESC LIMIT 1""",
        (ident,),
    ).fetchone()
    if not isinstance(row, sqlite3.Row):
        raise DesignerError("Choose an existing thread.")
    return row


def _detail(db: sqlite3.Connection, ident: int, author: bool) -> _Row:
    row = _head(db, ident)
    config = json.loads(row["config"])
    events = [
        dict(json.loads(event), cursor=cursor)
        for cursor, event in db.execute(
            "SELECT cursor,event FROM boundaries WHERE thread=? ORDER BY cursor",
            (ident,),
        )
    ]
    labels = {
        name: f"{binding.get('id', 'graph')} v{binding['version']}"
        for name, binding in config["bindings"].items()
    }
    state = json.loads(row["checkpoint"]).get("state", {}) if author else {}
    return dict(thread=_summary(row), events=events, bindings=labels, state=state)


def _capacity(db: sqlite3.Connection, cursor: int, extra: int) -> None:
    count, size = db.execute(
        "SELECT count(*),coalesce(sum(bytes),0) FROM threads"
    ).fetchone()
    events, used = db.execute(
        "SELECT count(*),coalesce(sum(bytes),0) FROM boundaries"
    ).fetchone()
    if (
        cursor > _MAX_CURSOR
        or events >= _MAX_EVENTS
        or (cursor == 1 and count >= _MAX_THREADS)
        or size + used + extra + _MAX_BOUNDARY > _MAX_BYTES
    ):
        raise DesignerError("Thread history full. Use a new project environment.")


def _agents(fleet: Fleet) -> dict[tuple[str, int], _Row]:
    return {
        (entry["id"], version): config
        for entry in fleet.request("author", {}, {})["agents"]
        if not entry["archived"]
        for version, config in enumerate(entry["versions"], 1)
    }


def _choices(fleet: Fleet, author: bool) -> list[_Row]:
    if not author:
        return []
    return [
        dict(id=key, version=rev, name=config["name"])
        for (key, rev), config in _agents(fleet).items()
    ]


def _branch(db: sqlite3.Connection, ident: int, at: int) -> tuple[_Row, _Row]:
    source = db.execute(
        "SELECT checkpoint,event FROM boundaries WHERE thread=? AND cursor=?",
        (ident, at),
    ).fetchone()
    if source is None or json.loads(source["event"])["status"] != "running":
        raise DesignerError("Branch from a running checkpoint.")
    checkpoint, event = map(json.loads, source)
    event.update(
        calls=[f"Restored thread {ident} · checkpoint {at}"],
        nodes=[],
        edges=[],
        writes=[],
    )

    return checkpoint, event


def _pinned_agents(
    fleet: Fleet, bindings: _Row, expected: _Row | None
) -> tuple[_Agent, str]:
    agents = _agents(fleet)

    def agent(key: str, revision: int) -> _Row:
        selected = agents.get((key, revision))
        if selected is None:
            raise DesignerError("Choose an active project agent revision.")
        return selected

    pins: _Row = {}
    # Fleet IDs can be reused after a lab restart. Pin the actual definition too.
    if type(bindings) is not dict:
        raise DesignerError("Supply task bindings.")
    for name, binding in bindings.items():
        if type(binding) is dict and binding.get("kind") == "agent":
            if (
                type(binding.get("id")) is not str
                or type(binding.get("version")) is not int
            ):
                raise DesignerError("Choose an active project agent revision.")
            fingerprint = _digest(agent(binding["id"], binding["version"]))
            if expected is not None and expected.get(name) != fingerprint:
                raise DesignerError("The pinned agent revision is unavailable.")
            pins[name] = fingerprint

    return agent, _encode(pins)


def _step(
    designer: Studio,
    version: int,
    config: _Row,
    prior: _Row | None,
    approve: bool,
    agent: _Agent,
) -> tuple[_Row, _Row]:
    def document(target: int) -> _Row:
        return dict(
            designer.request("editor", dict(op="get", version=target))["document"]
        )

    def resolve(target: int) -> _Row:
        if target == version:
            raise DesignerError("A graph cannot call its own version.")
        return document(target)

    return engine.step(document(version), config, prior, approve, resolve, agent)


def _write(
    db: sqlite3.Connection, designer: Studio, fleet: Fleet, body: _Row, allowed: bool
) -> _Row:
    op = body["op"]
    if "key" in body:
        digest = _digest(body)
        duplicate = db.execute(
            "SELECT id,digest FROM threads WHERE key=?", (body["key"],)
        ).fetchone()
        if duplicate:
            if digest != duplicate["digest"]:
                raise DesignerError("Request key already used for a different command.")
            return _detail(db, duplicate["id"], True)
    if not allowed:
        raise DesignerError(
            "Work paused or budget exhausted. Check the project budget."
        )

    cursor = 1
    prior = None
    pins: _Row = {}
    if op == "start":
        version = body["version"]
        config = {name: body[name] for name in ("inputs", "outputs", "bindings")}
    else:
        ident = body["id"]
        head = _head(db, ident)
        if head["cursor"] != body["cursor"]:
            raise DesignerError("Thread changed. Refresh before continuing.")
        version = head["version"]
        config = json.loads(head["config"])
        pins = json.loads(head["pins"])
        if op == "advance":
            cursor = head["cursor"] + 1
            status = _summary(head)["status"]
            if status not in ("running", "interrupted") or body["approve"] != (
                status == "interrupted"
            ):
                raise DesignerError(
                    "Advance a running thread or approve an interrupted review."
                )
            prior = json.loads(head["checkpoint"])

    agent, revisions = _pinned_agents(
        fleet, config["bindings"], pins if op != "start" else None
    )
    data = _encode(config)
    size = len(data.encode()) + len(revisions.encode())
    _capacity(db, cursor, size if cursor == 1 else 0)
    if op == "branch":
        checkpoint, event = _branch(db, body["id"], body["at"])
    else:
        checkpoint, event = _step(
            designer, version, config, prior, body.get("approve", False), agent
        )

    snapshot, metadata = _encode(checkpoint), _encode(event)
    length = len(snapshot.encode()) + len(metadata.encode())
    if length > _MAX_BOUNDARY:
        raise DesignerError("Reduce the synthetic checkpoint size.")
    if cursor == 1:
        ident = db.execute(
            """INSERT INTO threads(version,parent,origin,key,digest,config,pins,bytes)
            VALUES(?,?,?,?,?,?,?,?)""",
            (
                version,
                body.get("id"),
                body.get("at"),
                body["key"],
                digest,
                data,
                revisions,
                size,
            ),
        ).lastrowid
    db.execute(
        "INSERT INTO boundaries(thread,cursor,event,checkpoint,bytes) "
        "VALUES(?,?,?,?,?)",
        (ident, cursor, metadata, snapshot, length),
    )
    return dict(_detail(db, ident, True), _units=1)


def request(
    path: Path,
    designer: Studio | None,
    fleet: Fleet,
    role: str,
    body: _Row,
    allowed: bool,
) -> _Row:
    """BEGIN IMMEDIATE fences cursor checks, offline dispatch and append together."""
    op = body["op"]
    author = role == "author"
    if not author and (role != "reviewer" or op not in ("threads", "thread")):
        raise PermissionError
    try:
        command = _command(body)
        reading = op in ("threads", "thread")
        if reading and (not path.exists() or path.stat().st_size == 0):
            if op == "thread":
                raise DesignerError("Choose an existing thread.")
            return dict(threads=[], agents=_choices(fleet, author))
        mode = "ro" if reading else "rwc"
        with closing(
            sqlite3.connect(f"{path.absolute().as_uri()}?mode={mode}", uri=True)
        ) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN" if reading else "BEGIN IMMEDIATE")
            schema(db, *_SCHEMA, create=not reading)
            if op == "thread":
                return _detail(db, command["id"], author)
            if op == "threads":
                rows = db.execute("""SELECT t.id,t.version,t.parent,b.cursor,b.event
                    FROM threads t JOIN boundaries b ON b.thread=t.id
                    AND b.cursor=(SELECT max(cursor) FROM boundaries WHERE thread=t.id)
                    ORDER BY t.id DESC""")
                return dict(
                    threads=[_summary(row) for row in rows],
                    agents=_choices(fleet, author),
                )
            if designer is None:
                raise DesignerError("Select a saved version.")
            return _write(db, designer, fleet, command, allowed)
    except DesignerError:
        raise
    except (ValueError, TypeError, RecursionError, OverflowError) as exc:
        raise DesignerError("Supply bounded, valid thread data.") from exc
    except sqlite3.Error as exc:
        raise DesignerError("Thread history unavailable. Check local storage.") from exc
