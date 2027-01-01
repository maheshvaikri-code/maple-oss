"""Run a disposable Studio Agent Harness with a private synthetic journal."""

from __future__ import annotations

import json
import re
import secrets
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock, Thread
from time import monotonic
from typing import Any, Iterator
from uuid import UUID

from gateway import Dispatch, _serve

from maple.agent_harness import AgentHarness
from maple.agent_harness._lab import ARTICLES, GRANTS
from maple.agents._demo import preview

_ASSETS = {
    "/": ("../../tools/studio/agents.html", "text/html"),
    "/agents.css": ("../../tools/studio/agents.css", "text/css"),
    "/agents.js": ("../../tools/studio/agents.js", "text/javascript"),
}
_REQUESTS = {
    "exchange": {"code"},
    "list": set(),
    "submit": {"goal", "key"},
    "preview": {"goal", "pattern"},
    "step": {"id", "revision"},
    "decide": {"id", "revision", "approved"},
    "branch": {"id", "key"},
    "logout": set(),
}
_Record = dict[str, Any]


class _Sessions:
    def __init__(self, harness: AgentHarness) -> None:
        self._host = harness
        self._lock = Lock()
        self._codes: dict[str, str] = {}
        self._active: dict[str, tuple[str, float]] = {}
        self._expires = 0.0

    def issue(self) -> dict[str, str]:
        with self._lock:
            self._expires = monotonic() + 900
            codes = {name: secrets.token_hex(32) for name in GRANTS}
            self._codes = {code: name for name, code in codes.items()}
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
            tenant, actor, role = GRANTS[name]
            token = secrets.token_hex(32)
            self._active = {
                k: v
                for k, v in self._active.items()
                if v[0] != name and v[1] > monotonic()
            }
            self._active[token] = name, monotonic() + 900
            return dict(token=token, tenant=tenant, actor=actor, role=role)

    def authenticate(self, token: str) -> Dispatch | None:
        with self._lock:
            session = self._active.get(token)
            if not session or monotonic() >= session[1]:
                return None

        def dispatch(action: str, body: _Record) -> _Record:
            if action not in _REQUESTS or body.keys() != _REQUESTS[action]:
                raise ValueError
            with self._lock:
                if self._active.get(token) != session or monotonic() >= session[1]:
                    raise PermissionError
                if action == "logout":
                    del self._active[token]
                    return {"ok": True}
            if "key" in body:
                key = body["key"]
                if type(key) is not str or not re.fullmatch("[0-9a-f-]{36}", key):
                    raise ValueError
                parsed = UUID(key)
                if parsed.version != 4 or str(parsed) != key:
                    raise ValueError
            actor = session[0]
            if action == "preview":
                if GRANTS[actor][2] != "runner":
                    raise PermissionError
                return preview(body["goal"], body["pattern"])
            if action == "list":
                return {"runs": self._host.history(actor)}
            if action == "submit":
                if type(body["goal"]) is not str or body["goal"] not in ARTICLES:
                    raise ValueError
                return self._host.submit(actor, body["goal"], body["key"])
            if action == "step":
                return self._host.step(actor, body["id"], body["revision"])
            if action == "decide":
                return self._host.decide(
                    actor, body["id"], body["revision"], body["approved"]
                )
            if action == "branch":
                return self._host.branch(actor, body["id"], body["key"])
            raise ValueError

        return dispatch


@contextmanager
def lab() -> Iterator[tuple[str, _Sessions]]:
    with TemporaryDirectory(prefix="maple-agents-") as root:
        sessions = _Sessions(AgentHarness.synthetic(Path(root) / "runs.sqlite"))
        routes = tuple("/api/" + action for action in _REQUESTS)
        with _serve(
            0, sessions.authenticate, _ASSETS, routes, fleet_exchange=sessions.exchange
        ) as server:
            worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1})
            worker.start()
            try:
                yield f"http://127.0.0.1:{server.server_port}", sessions
            finally:
                server.shutdown()
                worker.join()


def main() -> None:
    check = sys.argv[1:] == ["--check"]
    if not check and (
        sys.argv[1:] or not sys.stdin.isatty() or not sys.stdout.isatty()
    ):
        raise SystemExit("Run in a private terminal or use --check for Chrome.")
    with lab() as (origin, sessions):
        if check:
            trial = Path(__file__).resolve().parent / "tests" / "agent-harness.mjs"
            subprocess.run(
                ["node", str(trial)],
                check=True,
                timeout=90,
                text=True,
                input=json.dumps(dict(origin=origin, codes=sessions.issue())),
            )
            return
        print("MAPLE Studio | Agent Harness", origin)
        while True:
            for name, code in sessions.issue().items():
                print(*GRANTS[name], code)
            if (
                input("Type codes to replace unused codes or press Return to close. ")
                != "codes"
            ):
                break


if __name__ == "__main__":
    main()
