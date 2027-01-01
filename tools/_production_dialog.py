"""Trusted host integration for cited Bot drafts, Workspace and registered events."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Callable

from maple.durable import Database
from tools._production_manifest import Bundle
from tools._production_service import event
from tools._workspace_agui import parse_turn
from tools._workspace_state import Workspace

__all__ = ["Dialog"]


class Dialog:
    """Bind one private review directory and two principals to an approved target.

    The host authenticates every session and resolves its current authorization
    to (tenant, workspace, principal, role). Never use client-provided claims.
    """

    def __init__(
        self,
        db: Database,
        bundle: Bundle,
        capability: str,
        directory: Path,
        documents: list[Path],
        resolve: Callable[[str], tuple[str, str, str, str]],
        *,
        author: str,
        reviewer: str,
    ):
        from maple_bot.engine import Bot

        deployment = bundle.select(capability)
        if (
            deployment.workspace != bundle.workspace
            or deployment.document["graph"]["inputs"] != ["question"]
            or not documents
            or not author.strip()
            or not reviewer.strip()
            or author == reviewer
        ):
            raise ValueError("Invalid dialog binding")
        self._roles = {"author": author, "reviewer": reviewer}
        self._scope = (bundle.tenant, bundle.workspace)
        self._resolve = resolve
        self._db = db
        self._deployment = deployment
        self._bot = Bot.load(documents)
        # Keep event identity stable across releases. Bind review to the exact release.
        self._stream = hashlib.sha256(
            json.dumps([*self._scope, author]).encode()
        ).hexdigest()
        pin = [self._stream, reviewer, capability, deployment.plan.fingerprint]
        self._source = "bot:" + hashlib.sha256(json.dumps(pin).encode()).hexdigest()
        self._store = Workspace(directory)
        try:
            for row in self._store.state("author")["items"]:
                for turn in [*row.get("history", []), row]:
                    if turn["source"] != self._source:
                        raise PermissionError("Unexpected review binding")
        except (OSError, ValueError):
            self.close()
            raise

    def close(self) -> None:
        self._store.close()

    def _role(self, session: str) -> str:
        tenant, space, actor, role = self._resolve(session)
        if (
            (tenant, space) != self._scope
            or role not in self._roles
            or self._roles[role] != actor
        ):
            raise PermissionError("Dialog access denied")
        return role

    def ask(self, session: str, body: dict[str, Any]) -> dict[str, Any]:
        role = self._role(session)
        if role != "author":
            raise PermissionError("Author required")
        thread, run, question, parent = parse_turn(body)
        quote = self._bot.ask(question)
        if not quote:
            raise ValueError("No cited answer")
        return self._store.create(
            role, thread, run, question, quote.replace("\t", " "), self._source, parent
        )

    def state(self, session: str) -> dict[str, Any]:
        return self._store.state(self._role(session))

    def decide(self, session: str, body: dict[str, Any]) -> dict[str, Any]:
        role = self._role(session)
        if isinstance(body, dict) and body.get("action") == "submit":
            draft = body.get("draft")
            if not isinstance(draft, str) or len(draft.encode()) > 4096:
                raise ValueError("Draft exceeds the model input limit")
        return self._store.decide(role, body)

    def deliver(self, session: str, thread: str, receipt: str) -> str:
        """Dispatch exactly the reviewed text after explicit author confirmation."""
        if self._role(session) != "author":
            raise PermissionError("Author required")
        for row in self._store.state("author")["items"]:
            if (
                row["threadId"] == thread
                and row["status"] == "completed"
                and row["receipt"] == receipt
                and row["source"] == self._source
            ):
                text = row["draft"]
                if len(text.encode()) > 4096:
                    raise ValueError("Approved text exceeds the model input limit")
                return event(
                    self._db,
                    self._deployment,
                    "workspace.bot",
                    f"{self._stream}:{thread}:{row['runId']}",
                    {"question": text},
                )
        raise PermissionError("Approved receipt required")
