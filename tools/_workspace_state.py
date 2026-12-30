"""Process-local synthetic review state. The host supplies authenticated roles."""

import re
from threading import Lock
from typing import Any
from unicodedata import category
from uuid import uuid4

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


class Workspace:
    """Thread-safe review store. One lock protects both versions and their snapshots."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._originals: dict[str, dict[str, Any]] = {}
        self._items: dict[str, dict[str, Any]] = {}

    def _snapshot(self, role: str) -> dict[str, Any]:
        return {
            "role": role,
            "items": [
                item.copy()
                for item in reversed(self._items.values())
                if role == "author"
                or item["status"] in ("pending", "rejected", "completed")
            ],
        }

    def state(self, role: str) -> dict[str, Any]:
        """Read only visible items, newest thread first."""
        if role not in ("author", "reviewer"):
            raise PermissionError("unknown role")
        with self._lock:
            return self._snapshot(role)

    def create(
        self,
        role: str,
        thread_id: str,
        run_id: str,
        question: str,
        draft: str,
        source: str,
    ) -> dict[str, Any]:
        """Record a parsed run and replay the original on exact retry."""
        if role != "author":
            raise PermissionError("author required")
        item = {
            "threadId": thread_id,
            "runId": run_id,
            "question": question,
            "draft": draft,
            "source": source,
            "status": "draft" if source else "miss",
            "revision": 1,
            "receipt": "",
        }
        with self._lock:
            original = self._originals.get(thread_id)
            if original == item:
                return original.copy()
            if original or any(row["runId"] == run_id for row in self._items.values()):
                raise Conflict("run or thread already exists")
            if len(self._items) >= _MAX_THREADS:
                raise OverflowError("workspace full")
            # All fields are scalars. Decisions replace rows to preserve replay.
            self._originals[thread_id] = self._items[thread_id] = item
            return item.copy()

    def decide(self, role: str, body: dict[str, Any]) -> dict[str, Any]:
        """Apply one transition to the requested revision and return a snapshot."""
        thread, revision, action, draft = _decision(role, body)
        with self._lock:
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
            self._items[thread] = updated
            return self._snapshot(role)
