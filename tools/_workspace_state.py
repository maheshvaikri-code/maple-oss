"""Synthetic review state. The host supplies authenticated roles."""

import re
from copy import deepcopy
from pathlib import Path
from threading import Lock
from typing import Any
from unicodedata import category
from uuid import uuid4

from tools._workspace_store import Store

_MAX_RUNS = 8
_MAX_THREADS = 50
_MAX_DRAFT = 1500


class Conflict(Exception):
    """A run identity was reused or a decision no longer applies."""


def _decision(role: str, body: dict[str, Any]) -> tuple[str, int, str, str]:
    if not isinstance(body, dict):
        raise ValueError("expected a decision object")
    action = body.get("action")
    if action not in ("approve", "reject", "submit"):
        raise ValueError("unknown decision")
    if role != ("author" if action == "submit" else "reviewer"):
        raise PermissionError("role cannot perform decision")

    fields = {"threadId", "revision", "action"}
    if action == "submit":
        fields.add("draft")
    if body.keys() != fields:
        raise ValueError("unexpected decision fields")
    thread = body["threadId"]
    revision = body["revision"]
    if not isinstance(thread, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", thread):
        raise ValueError("invalid thread ID")
    if type(revision) is not int or revision < 1:
        raise ValueError("expected positive integer revision")

    draft = body.get("draft", "")
    if action == "submit":
        if not isinstance(draft, str) or not 1 <= len(draft.strip()) <= _MAX_DRAFT:
            raise ValueError("invalid draft length")
        if any(c != "\n" and category(c) in ("Cc", "Cs") for c in draft):
            raise ValueError("invalid draft character")
    return thread, revision, action, draft.strip()


def _validate_runs(runs: list[Any], seen: set[str]) -> None:
    for run in runs:
        if not isinstance(run, dict) or run.keys() != {
            "runId",
            "question",
            "draft",
            "source",
        }:
            raise ValueError("invalid run")
        if not all(isinstance(v, str) for v in run.values()):
            raise ValueError("invalid run fields")
        if (
            not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", run["runId"])
            or run["runId"] in seen
        ):
            raise ValueError("invalid run identity")
        seen.add(run["runId"])
        for key, limit in (
            ("question", 500),
            ("draft", _MAX_DRAFT),
            ("source", 500),
        ):
            text = run[key]
            if (
                len(text) > limit
                or (key != "source" and not text.strip())
                or any(
                    category(c) in ("Cc", "Cs") and not (key == "draft" and c == "\n")
                    for c in text
                )
            ):
                raise ValueError("invalid run text")


def _validate(threads: dict[str, Any]) -> None:
    if len(threads) > _MAX_THREADS:
        raise ValueError("too many threads")
    seen: set[str] = set()
    for thread, row in threads.items():
        if not isinstance(row, dict) or row.keys() != {
            "runs",
            "draft",
            "revision",
            "status",
            "receipt",
        }:
            raise ValueError("invalid thread")
        runs = row["runs"]
        if not isinstance(runs, list) or not 1 <= len(runs) <= _MAX_RUNS:
            raise ValueError("invalid run count")
        _validate_runs(runs, seen)
        _, revision, _, draft = _decision(
            "author",
            dict(
                threadId=thread,
                revision=row["revision"],
                action="submit",
                draft=row["draft"],
            ),
        )
        delta = revision - len(runs)
        status = row["status"]
        receipt = row["receipt"]
        if delta == 0:
            valid = (
                status == ("draft" if runs[-1]["source"] else "miss")
                and row["draft"] == runs[-1]["draft"]
            )
        else:
            valid = (
                delta > 0
                and runs[-1]["source"]
                and draft == row["draft"]
                and (
                    status == "pending"
                    if delta % 2
                    else status in ("rejected", "completed")
                )
            )
        if (
            not valid
            or not isinstance(receipt, str)
            or not re.fullmatch(
                r"[0-9a-f]{32}" if status == "completed" else "", receipt
            )
        ):
            raise ValueError("invalid review state")


def _item(thread: str, row: dict[str, Any], index: int | None = None) -> dict[str, Any]:
    """Project current review state, or an original run for an exact retry."""
    runs = row["runs"]
    if index is None:
        item = dict(runs[-1], **{k: v for k, v in row.items() if k != "runs"})
        index = len(runs) - 1
    else:
        run = runs[index]
        item = dict(
            run,
            revision=index + 1,
            status="draft" if run["source"] else "miss",
            receipt="",
        )
    item["threadId"] = thread
    if index:
        item["history"] = deepcopy(runs[:index])
    return item


class Workspace:
    """Thread-safe review state. One lock serializes snapshots and durable writes."""

    def __init__(self, directory: Path | None = None) -> None:
        self._lock = Lock()
        self._store = Store(directory) if directory is not None else None
        try:
            self._items = self._store.load() if self._store else {}
            _validate(self._items)
        except ValueError:
            self.close()
            raise

    def close(self) -> None:
        """Release the optional directory lock after serving requests."""
        with self._lock:
            if self._store:
                self._store.close()

    def _commit(self, thread: str, row: dict[str, Any]) -> None:
        updated = self._items | {thread: row}
        if self._store:
            _validate(updated)
            self._store.save(updated)
        self._items = updated

    def _snapshot(self, role: str) -> dict[str, Any]:
        items = []
        for thread, row in reversed(self._items.items()):
            if role == "author":
                items.append(_item(thread, row))
            elif row["status"] in ("pending", "completed", "rejected"):
                visible = _item(thread, row)
                visible.pop("history", None)
                items.append(visible)
        return {"role": role, "items": items}

    def state(self, role: str) -> dict[str, Any]:
        """Read only visible items, newest thread first."""
        if role not in ("author", "reviewer"):
            raise PermissionError("unknown role")
        with self._lock:
            if self._store:
                self._store.check()
            return self._snapshot(role)

    def create(
        self,
        role: str,
        thread_id: str,
        run_id: str,
        question: str,
        draft: str,
        source: str,
        parent: str | None = None,
    ) -> dict[str, Any]:
        """Record a parsed run and replay the original on exact retry."""
        if role != "author":
            raise PermissionError("author required")
        run = dict(runId=run_id, question=question, draft=draft, source=source)
        with self._lock:
            if self._store:
                self._store.check()
            for thread, row in self._items.items():
                for index, existing in enumerate(row["runs"]):
                    if existing["runId"] != run_id:
                        continue
                    previous = row["runs"][index - 1]["runId"] if index else None
                    if thread == thread_id and existing == run and previous == parent:
                        return _item(thread, row, index)
                    raise Conflict("run already exists")
            current = self._items.get(thread_id)
            if current is None:
                if parent is not None:
                    raise Conflict("missing parent")
                if len(self._items) >= _MAX_THREADS:
                    raise OverflowError("workspace full")
                runs = [run]
            else:
                if (
                    current["status"] not in ("draft", "miss")
                    or parent != current["runs"][-1]["runId"]
                ):
                    raise Conflict("unavailable parent")
                if len(current["runs"]) >= _MAX_RUNS:
                    raise OverflowError("thread full")
                runs = [*current["runs"], run]
            updated = dict(
                runs=runs,
                revision=len(runs),
                draft=draft,
                status="draft" if source else "miss",
                receipt="",
            )
            self._commit(thread_id, updated)
            return _item(thread_id, updated)

    def decide(self, role: str, body: dict[str, Any]) -> dict[str, Any]:
        """Apply one transition to the requested revision and return a snapshot."""
        thread, revision, action, draft = _decision(role, body)
        with self._lock:
            if self._store:
                self._store.check()
            current = self._items.get(thread)
            if current is None or current["revision"] != revision:
                raise Conflict("revision unavailable")
            updated = dict(current, revision=revision + 1)
            if action == "submit":
                if current["status"] not in ("draft", "rejected"):
                    raise Conflict("not editable")
                updated.update(status="pending", draft=draft)
            elif current["status"] != "pending":
                raise Conflict("not pending")
            elif action == "approve":
                updated.update(status="completed", receipt=uuid4().hex)
            else:
                updated.update(status="rejected")
            self._commit(thread, updated)
            return self._snapshot(role)
