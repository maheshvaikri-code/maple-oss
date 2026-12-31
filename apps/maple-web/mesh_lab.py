"""Studio's private offline network lab. Manual ticks, no federation traffic."""

from __future__ import annotations

import json
import secrets
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock, Thread
from time import monotonic
from typing import Any, Iterator

from gateway import Dispatch, _serve
from mesh_host import Host

from maple.agent_harness._lab import GRANTS

_ASSETS = {
    "/": ("../../tools/studio/mesh.html", "text/html"),
    "/mesh.css": ("../../tools/studio/mesh.css", "text/css"),
    "/mesh.js": ("../../tools/studio/mesh.js", "text/javascript"),
    "/network.js": ("dist/network.js", "text/javascript"),
    "/continuity.js": ("dist/continuity.js", "text/javascript"),
}
_ROLES = {
    **GRANTS,
    "pat": ("red", "pat", "peer"),
    "lee": ("red", "lee", "peer"),
    "sam": ("red", "sam", "operator"),
    "maya": ("blue", "maya", "peer"),
    "kim": ("blue", "kim", "operator"),
}
_FIELDS = {
    "exchange": {"code"},
    "snapshot": set(),
    "logout": set(),
    "events": set(),
    "register": {"topic"},
    "submit": {"key", "topic"},
    "accept": {"id", "revision", "topic"},
    "reassign": {"id", "revision"},
    "tick": {"id", "revision"},
    "decide": {"id", "revision", "approved"},
    "branch": {"id", "key"},
    "configure": {"revision", "release", "paused"},
}
_AUTHORITY = {
    "runner": {"submit", "branch", "reassign"},
    "peer": {"register", "accept"},
    "operator": {"tick", "configure", "events"},
    "reviewer": {"decide"},
}
_Record = dict[str, Any]


class _Sessions:
    def __init__(self, root: Path):
        self.host = Host(root)
        self._lock = Lock()
        self._lab = secrets.token_hex(12)
        self._codes: dict[str, str] = {}
        self._active: dict[str, tuple[str, float]] = {}
        self._expires = 0.0

    def issue(self, *, resume: bool = False) -> dict[str, str]:
        with self._lock:
            codes = {name: secrets.token_hex(32) for name in _ROLES}
            if resume:
                codes["resume"] = secrets.token_hex(32)
            self._codes = {
                code: ("alice" if name == "resume" else name)
                for name, code in codes.items()
            }
            self._expires = monotonic() + 900
            return codes

    def exchange(self, action: str, body: _Record) -> _Record:
        if (
            action != "exchange"
            or body.keys() != {"code"}
            or type(body["code"]) is not str
        ):
            raise ValueError
        with self._lock:
            name = self._codes.pop(body["code"], None)
            if not name or monotonic() >= self._expires:
                raise PermissionError
            tenant, actor, role = _ROLES[name]
            token = secrets.token_hex(32)
            self._active = {
                k: v
                for k, v in self._active.items()
                if v[0] != name and v[1] > monotonic()
            }
            self._active[token] = name, monotonic() + 900
            return dict(
                token=token,
                actor=actor,
                role=role,
                tenant=tenant,
                scope=f"{self._lab}-{tenant}-{actor}",
            )

    def authenticate(self, token: str) -> Dispatch | None:
        with self._lock:
            session = self._active.get(token)
            if not session or monotonic() >= session[1]:
                return None

        def dispatch(action: str, body: _Record) -> _Record:
            if action not in _FIELDS or body.keys() != _FIELDS[action]:
                raise ValueError
            with self._lock:
                if self._active.get(token) != session or monotonic() >= session[1]:
                    raise PermissionError
                if action == "logout":
                    del self._active[token]
                    return {"ok": True}
            tenant, actor, role = _ROLES[session[0]]
            if action != "snapshot" and action not in _AUTHORITY[role]:
                raise PermissionError
            return self._execute(tenant, actor, action, body)

        return dispatch

    def _execute(self, tenant: str, actor: str, action: str, body: _Record) -> _Record:
        relay = self.host.relay
        if action in ("snapshot", "events"):
            return self.host.snapshot(tenant, actor, export=action == "events")
        if action == "register":
            return relay.register(tenant, actor, body["topic"], "partner.test")
        if action == "submit":
            return relay.submit(tenant, actor, body["key"], body["topic"])
        if action == "configure":
            relay.configure(tenant, body["revision"], body["release"], body["paused"])
            return {"ok": True}
        uid = body["id"]
        if action == "branch":
            source = next(
                (job for job in relay.snapshot(tenant)["jobs"] if job["id"] == uid),
                None,
            )
            if source is None:
                raise LookupError
            return relay.submit(tenant, actor, body["key"], source["topic"], uid)
        revision = body["revision"]
        if action == "accept":
            return relay.accept(tenant, actor, uid, revision, body["topic"])
        if action == "reassign":
            return relay.reassign(tenant, actor, uid, revision)
        if action == "tick":
            return self.host.tick(tenant, uid, revision)
        if action == "decide":
            return self.host.decide(tenant, actor, uid, revision, body["approved"])
        raise ValueError


@contextmanager
def lab() -> Iterator[tuple[str, _Sessions]]:
    with TemporaryDirectory(prefix="maple-network-") as root:
        sessions = _Sessions(Path(root))
        routes = tuple("/api/" + action for action in _FIELDS)
        with _serve(
            0, sessions.authenticate, _ASSETS, routes, fleet_exchange=sessions.exchange
        ) as server:
            thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1})
            thread.start()
            try:
                yield f"http://127.0.0.1:{server.server_port}", sessions
            finally:
                server.shutdown()
                thread.join()


def main() -> None:
    check = sys.argv[1:] == ["--check"]
    if not check and (
        sys.argv[1:] or not sys.stdin.isatty() or not sys.stdout.isatty()
    ):
        raise SystemExit("Run in a private terminal or use --check for Chrome.")
    with lab() as (origin, sessions):
        if check:
            trial = Path(__file__).resolve().parent / "tests" / "mesh.mjs"
            subprocess.run(
                ["node", str(trial)],
                check=True,
                timeout=90,
                text=True,
                input=json.dumps(
                    dict(origin=origin, codes=sessions.issue(resume=True))
                ),
            )
            return
        print("MAPLE Studio | Network simulation", origin)
        while True:
            for name, code in sessions.issue().items():
                print(*_ROLES[name], code)
            if (
                input("Type codes to replace unused codes or press Return to close. ")
                != "codes"
            ):
                break


if __name__ == "__main__":
    main()
