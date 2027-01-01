"""Owner-only local Designer history. No live grants or worker credentials."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from tools._studio_ecosystem import Lab, _ProjectDesigner
from tools._workspace_store import Store, _private

_Row = dict[str, Any]
_FIELDS = {
    "project-info": set(),
    "project-draft": {"revision", "base", "document"},
    "project-note": {"version", "text"},
    "project-publish": {"version"},
    "project-import": {"digest", "base"},
    "project-retest": {"version"},
}


def _encode(value: object) -> str:
    return json.dumps(value, allow_nan=False, separators=(",", ":"))


def _digest(value: object) -> str:
    return hashlib.sha256(_encode(value).encode()).hexdigest()


def _directory(path: Path) -> None:
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode):
        raise ValueError("Expected a private directory")
    _private(info, 0o700)


class Home:
    """One launcher per trusted directory. All commands hold the project router lock."""

    def __init__(
        self,
        path: Path,
        stack: ExitStack,
        persistent: bool = True,
        *,
        recover: bool = False,
    ) -> None:
        if recover and not persistent:
            raise ValueError("Graph recovery requires a persistent home")
        if os.name != "posix":
            raise OSError("Studio graph home requires POSIX")
        self.recover = recover
        _directory(path)
        path = path.resolve(strict=True)
        for item in path.iterdir():
            if not re.fullmatch(r"projects|shared|[0-9a-f]{64}", item.name):
                raise ValueError("Use a dedicated graph directory")
            _directory(item)
            if not recover and (item / "PG_VERSION").exists():
                raise ValueError("This graph home requires --recover-graphs")
        self.path = path
        self.persistent = persistent
        self.stack = stack
        self.stores: dict[str, Store] = {}
        self.live: dict[str, Any] = {}
        shared = self._store("shared")
        if not recover and shared.load():
            raise ValueError("This graph home requires --recover-graphs")

    def _store(self, label: str) -> Store:
        if label not in self.stores:
            folder = self.path / label
            folder.mkdir(mode=0o700, exist_ok=True)
            store = Store(folder)
            self.stack.callback(store.close)
            self.stores[label] = store
        store = self.stores[label]
        store.check()
        return store

    def bind(self, lab: Lab, stage: str, runtime: Any) -> Project:
        ident = _digest([*lab.scope, stage])
        folder = self.path / ident
        folder.mkdir(mode=0o700, exist_ok=True)
        _directory(folder)
        file = folder / "design.sqlite"
        for entry in folder.iterdir():
            if entry.name not in ("design.sqlite", "design.sqlite-journal"):
                raise ValueError("Unexpected Designer file")
            _private(entry.lstat(), 0o600)
        existing = file.exists()
        history = self._store(_digest(["history", *lab.scope, stage]))
        if existing != bool(history.load()) or (existing and not file.stat().st_size):
            raise ValueError("Incomplete Designer history. Restore a consistent copy.")
        if not existing:
            file.touch(mode=0o600, exist_ok=False)
        lab._designer = _ProjectDesigner(file)
        self.live[ident] = runtime
        return Project(self, lab, stage, runtime, existing)


class Project:
    def __init__(self, home: Home, lab: Lab, stage: str, runtime: Any, existing: bool):
        self.home = home
        self.lab = lab
        self.stage = stage
        self.runtime = runtime
        self.store = home._store(_digest(["history", *lab.scope, stage]))
        self.mail = home._store(_digest(["promotion", *lab.scope]))
        self.state = self.store.load()
        if existing != bool(self.state):
            raise ValueError("Incomplete Designer history. Restore a consistent copy.")
        if not existing:
            self._save(notes=[], history=[], revision=0, recipes={}, imports={})
        self._settle()
        self.runtime._bindings().persist = self._tested

    def _tested(self, version: int, result: _Row) -> None:
        recipe = _encode(result["recipe"])
        self._record(
            "author",
            "component-test",
            version,
            result["evidence"]["digest"],
            recipes={**self.state["recipes"], str(version): recipe},
        )

    def _settle(self) -> None:
        pending = self.state.get("pending")
        if not pending:
            return
        v = pending["version"]
        saved = self.lab.graph_request(
            *self.lab.scope, "author", dict(op="get", version=v)
        )
        if "document" not in saved:
            history = self.lab.graph_request(*self.lab.scope, "author", dict(op="list"))
            if "versions" not in history or any(
                x["id"] >= v for x in history["versions"]
            ):
                raise ValueError("Cannot confirm the imported version")
            self._save(pending=None)
            return
        if _digest(saved["document"]) != pending["document"]:
            raise ValueError("Unexpected graph during import recovery")
        self._record(
            "author",
            "project-import",
            v,
            pending["digest"],
            pending=None,
            imports={**self.state["imports"], str(v): pending["digest"]},
            recipes={**self.state["recipes"], str(v): pending["recipe"]},
        )

    def _save(self, **update: Any) -> None:
        self.store.check()
        state = {**self.state, **update}
        self.store.save(state)
        self.state = state

    def _record(
        self, role: str, op: str, version: object, detail: str = "", **changes: Any
    ) -> None:
        row = dict(
            role=role,
            action=op,
            version=version,
            detail=detail,
            at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        )
        self._save(history=[row, *self.state["history"][:127]], **changes)

    def request(self, source: Any, body: _Row) -> _Row:
        if getattr(
            source.lab_graph, "__self__", None
        ) is not self.lab or source.role not in ("author", "reviewer"):
            raise PermissionError
        op = body.get("op")
        if type(op) is not str:
            return dict(error="Choose a graph operation.")
        self.store.check()
        self._settle()
        role = source.role
        if op.startswith("project-"):
            if op not in _FIELDS or body.keys() - {"op"} != _FIELDS[op]:
                return dict(error="Check the project command.")
            if role != "author" and op not in ("project-info", "project-note"):
                raise PermissionError
            if "version" in body and (
                type(body["version"]) is not int or not 1 <= body["version"] <= 256
            ):
                return dict(error="Select a saved version.")
            return self._project(source, op, body)
        v = body.get("version")
        saved = self.state["recipes"].get(str(v)) if type(v) is int else None
        if (
            op == "component-test"
            and self.home.recover
            and type(v) is int
            and v in self.runtime._pins
        ):
            if role != "author":
                raise PermissionError
            if (
                not saved
                or saved == "{}"
                or _encode(dict(bindings=body.get("bindings"), suite=body.get("suite")))
                != saved
            ):
                return dict(error="Save a new version to change registered bindings.")
        if saved == "{}" and op == "component-test":
            return dict(error="Save a new version to change the imported defaults.")
        if saved and saved != "{}":
            if op == "propose" and not self.runtime._bindings().recipe(v):
                return dict(error="Run the saved component tests again before review.")
            if (
                op == "component-test"
                and str(v) in self.state["imports"]
                and _encode(
                    dict(bindings=body.get("bindings"), suite=body.get("suite"))
                )
                != saved
            ):
                return dict(
                    error="Imported bindings are pinned. Save a new version to edit."
                )
        result: _Row = self.runtime.request(source, body)
        if "error" in result:
            return result
        if (
            op == "component-list"
            and role == "author"
            and saved
            and saved != "{}"
            and not result["revision"]
        ):
            result.update(json.loads(saved))
        if op in ("propose", "decide", "approve", "submit") or op.startswith(
            "control-"
        ):
            detail = str(body.get("runId") or body.get("fingerprint") or "")
            if op == "decide":
                detail = ("approved " if body["approve"] else "rejected ") + detail
            self._record(role, op, v, detail)
        return result

    def _project(self, source: Any, op: str, b: _Row) -> _Row:
        role = source.role
        state = self.state

        def design(action: str, **fields: Any) -> _Row:
            return self.lab.graph_request(
                *self.lab.scope, role, dict(op=action, **fields)
            )

        self.mail.check()
        package = self.mail.load() if self.stage == "staging" else {}
        if op == "project-info":
            result = dict(
                environment=self.stage,
                persistent=self.home.persistent,
                recover=self.home.recover,
                notes=state["notes"],
                history=state["history"],
                revision=state["revision"],
                incoming=package.get("summary"),
            )
            if role == "author" and state.get("draft"):
                result["draft"] = json.loads(state["draft"])
            return result
        if op == "project-draft":
            doc = b["document"]
            if (
                type(doc) is not dict
                or set(doc) != {"graph", "positions", "effects", "policy"}
                or not isinstance(doc["graph"], dict)
                or not isinstance(doc["graph"].get("nodes"), dict)
                or len(_encode(doc).encode()) > 512 * 1024
            ):
                return dict(error="Draft must be a Designer document within 512 KiB.")
            latest = design("list")["versions"]
            if (
                type(b["revision"]) is not int
                or b["revision"] != state["revision"]
                or type(b["base"]) is not int
                or b["base"] != (latest[0]["id"] if latest else 0)
            ):
                return dict(
                    error="A newer draft or version exists. Check project history."
                )
            self._save(
                draft=_encode(dict(base=b["base"], document=doc)),
                revision=state["revision"] + 1,
            )
            return dict(revision=self.state["revision"])
        if op == "project-import":
            return self._import(source, package, b)
        v = b["version"]
        if op == "project-note":
            text = b["text"]
            if (
                type(text) is not str
                or not text.strip()
                or len(text) > 500
                or not text.isprintable()
                or not design("get", version=v).get("document")
            ):
                return dict(
                    error="Use a saved version and one line of 1–500 characters."
                )
            row = dict(role=role, version=v, text=text.strip())
            self._record(role, op, v, notes=[row, *state["notes"][:63]])
            return dict(saved=True)
        if op == "project-retest":
            recipe = state["recipes"].get(str(v))
            if not recipe or recipe == "{}":
                return dict(error="No recorded suite for this version.")
            current = self.runtime.request(source, dict(op="component-list", version=v))
            return self.request(
                source,
                dict(
                    op="component-test",
                    version=v,
                    revision=current["revision"],
                    **json.loads(recipe),
                ),
            )
        release = self.runtime._releases.get(v)
        if self.stage != "development" or not self._eligible(release):
            return dict(error="Select an active approved development version.")
        artifact = dict(
            document=release.document, recipe=self.runtime._bindings().recipe(v)
        )
        summary = dict(
            version=v,
            name=release.document["graph"]["name"],
            digest=_digest(artifact),
            fingerprint=release.item.plan.fingerprint,
        )
        self.mail.save(dict(summary=summary, artifact=_encode(artifact)))
        self._record(role, op, v, summary["digest"])
        return summary

    @staticmethod
    def _eligible(release: Any) -> bool:
        return bool(
            release
            and release.state == "approved"
            and release.admitting
            and release.running
        )

    def _import(self, source: Any, package: _Row, body: _Row) -> _Row:
        summary = package.get("summary")
        dev = self.home.live.get(_digest([*self.lab.scope, "development"]))
        if (
            not summary
            or not dev
            or type(body["base"]) is not int
            or body["digest"] != summary["digest"]
        ):
            return dict(error="Refresh the staging handoff.")
        release = dev._releases.get(summary["version"])
        data = json.loads(package["artifact"])
        digest = _digest(data)
        if (
            not self._eligible(release)
            or release.item.plan.fingerprint != summary["fingerprint"]
            or digest != body["digest"]
            or digest in self.state["imports"].values()
        ):
            return dict(error="The handoff is inactive or already imported.")
        current = self.lab.graph_request(*self.lab.scope, "author", dict(op="list"))[
            "versions"
        ]
        if body["base"] != (current[0]["id"] if current else 0):
            return dict(error="Refresh the saved versions before importing.")
        # Journal the pin first. A crash after the SQLite commit is recovered
        # before accepting a proposal, even if the next Store write failed.
        recipe = data["recipe"]
        v = body["base"] + 1
        self._save(
            pending=dict(
                version=v,
                digest=digest,
                recipe=_encode(recipe),
                document=_digest(data["document"]),
            )
        )
        result = self.lab.graph_request(
            *self.lab.scope,
            "author",
            dict(op="save", base=body["base"], document=data["document"]),
        )
        self._settle()
        if "error" in result:
            return result
        if recipe:
            test = self.request(source, dict(op="project-retest", version=v))
            if not test.get("evidence", {}).get("passed"):
                return dict(
                    version=v,
                    warning="Restore matching components and rerun before review.",
                )
        return dict(version=v)
