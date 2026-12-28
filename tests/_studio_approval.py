"""An extra approval credential for a single disposable Studio reviewer."""

from __future__ import annotations

import re
import secrets
from dataclasses import replace
from threading import Lock
from typing import Any
from uuid import UUID

from maple.durable import DurableClient, DurableError
from tools._studio_data import StudioData
from tools._studio_directory import Conflict


class LabReview:
    """One shared attempt budget per lab. PostgreSQL serializes decisions."""

    def __init__(self, source: StudioData, key: str) -> None:
        self._source = source
        self._client = DurableClient(
            replace(source._runtime, user="workflow_reviewer"), source._workspace
        )
        self._key = key
        self._remaining = 5
        self._lock = Lock()

    def _authenticate(self, key: object) -> None:
        with self._lock:
            if not self._remaining:
                raise DurableError("FORBIDDEN")
            if (
                not isinstance(key, str)
                or len(key) > 64
                or not key.isascii()
                or not secrets.compare_digest(key, self._key)
            ):
                self._remaining -= 1
                raise DurableError("FORBIDDEN")

    def __call__(self, body: dict[str, Any]) -> dict[str, Any]:
        source = self._source
        if (
            source.role != "reviewer"
            or source._operator.user != "reviewer"
            or source._workspace != self._client.workspace
            or source._runtime.user != "observer"
        ):
            raise DurableError("FORBIDDEN")
        source._changes().current()
        if not isinstance(body, dict) or set(body) not in (
            {"id"},
            {"id", "revision", "key"},
        ):
            raise ValueError("Invalid review fields")
        run = body["id"]
        if not isinstance(run, str) or len(run) != 36 or str(UUID(run)) != run:
            raise ValueError("Invalid run")
        if "revision" in body:
            revision = body["revision"]
            if not isinstance(revision, str) or not re.fullmatch(
                "[1-9][0-9]{0,18}", revision
            ):
                raise ValueError("Invalid revision")
            self._authenticate(body["key"])

        status = self._client.status(run)
        if status["principal"] == self._client.db.user:
            raise DurableError("FORBIDDEN")
        if status["state"] != "awaiting_approval":
            raise Conflict()
        if "revision" not in body:
            return dict(
                id=run,
                workflow=status["workflow"],
                version=status["version"],
                revision=str(status["revision"]),
                stage=status["stage"],
                tasks=[task["name"] for task in status["tasks"]],
            )
        try:
            self._client.approve(run, int(revision), "Disposable Studio lab review")
        except DurableError as error:
            if error.code in ("STALE_REVISION", "INVALID_TRANSITION"):
                raise Conflict() from error
            raise
        return {"approved": True}
