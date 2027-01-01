"""Process-local lab only. Neither a durable queue nor a production executor."""

from __future__ import annotations

import json
import secrets
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import TYPE_CHECKING, Any

from maple.autonomy.graph import GraphDefinition
from maple.autonomy.workflow import Workflow, WorkflowContext
from maple.durable import DurableError
from tests._studio_receipts import Receipts
from tools._studio_data import StudioData
from tools._studio_directory import Conflict
from tools._studio_review import prepare_review

if TYPE_CHECKING:
    from tools._studio_workflow_library import Library


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _compile(text: str) -> Workflow:
    definition = GraphDefinition(text)
    graph = json.loads(text)
    nodes = graph["nodes"]
    if (
        graph["inputs"]
        or "required_stages" in graph
        or "max_steps" in graph
        or len(nodes) > 64
    ):
        raise ValueError("Outside the synthetic profile")
    # Compare the complete topology with a Builder chain or a single Routes
    # decision. General GraphDefinition validation also accepts hybrid graphs.
    entry = graph["entry"]
    root = nodes[entry]
    terminal = {"next": "__end__"}
    state: dict[str, str] = {}
    output: dict[str, str] = {}
    expected: dict[str, dict[str, Any]] = {}
    if "select" in root:
        key, routes = root["select"], root["routes"]
        targets = set(routes.values())
        if not 2 <= len(routes) <= 62 or len(targets) != len(routes):
            raise ValueError("Expected distinct destination nodes")
        expected = {name: terminal for name in targets}
        expected[entry] = dict(select=key, writes=[key], routes=routes)
        state[key] = "string"
        output[key] = next(iter(routes))
    elif "fork" in root:
        branches, join = root["fork"], root["join"]
        if len(branches) < 2:
            raise ValueError("Expected parallel branches")
        expected = {name: {} for name in branches}
        expected[entry] = dict(fork=branches, join=join)
        expected[join] = terminal
    else:
        name = entry
        while name != "__end__":
            if name in expected or "next" not in nodes[name]:
                raise ValueError("Expected direct steps")
            target = nodes[name]["next"]
            expected[name] = {"next": target}
            name = target
    if nodes != expected or graph["state"] != state:
        raise ValueError("Use a Builder or Routes definition")

    def synthetic(context: WorkflowContext) -> dict[str, str]:
        return output.copy() if context.node_name == entry else {}

    return definition.compile(dict.fromkeys(nodes, synthetic))


class Submissions:
    """One trusted disposable process owns the two role endpoints and key."""

    def __init__(
        self,
        tenant: str,
        workspace: str,
        key: str,
        *,
        receipts: Path | None = None,
        review_workspace: str | None = None,
    ) -> None:
        self._scope = (tenant, workspace)
        self.review_workspace = review_workspace or workspace
        self._receipts = (
            Receipts(receipts, self._scope) if receipts is not None else None
        )
        self.library: Library | None = None
        self._key = key
        self._remaining = 5
        self._lock = Lock()
        self._items: dict[str, dict[str, Any]] = {}

    def request(self, source: StudioData, body: dict[str, Any]) -> dict[str, Any]:
        role = source.role
        if (
            role not in ("author", "reviewer")
            or role != source._operator.user
            or (source._tenant, source._workspace) != self._scope
            or vars(source).get("lab_review_workspace", source._workspace)
            != self.review_workspace
        ):
            raise DurableError("FORBIDDEN")
        with self._lock:
            policy = source._changes().current()[0]
            if not body:
                return dict(
                    items=[
                        {k: v for k, v in item.items() if k != "text"}
                        for item in reversed(list(self._items.values()))
                    ]
                )
            op = body.get("op")
            if op == "workflow":
                if self.library is None:
                    raise DurableError("FORBIDDEN")
                if body.get("action") == "decide":
                    if role != "reviewer":
                        raise DurableError("FORBIDDEN")
                    body = body.copy()
                    self._check_key(body.pop("key", None))
                return self.library.request(role, body, str(policy))
            if op not in ("submit", "inspect", "approve", "reject", "withdraw"):
                raise ValueError("Invalid submission operation")
            if op != "inspect" and (op in ("submit", "withdraw")) != (role == "author"):
                raise DurableError("FORBIDDEN")
            digest = body.get("sha256")
            if not isinstance(digest, str) or len(digest) != 64:
                raise ValueError("Invalid digest")
            if op == "submit":
                if set(body) != {"op", "text", "version", "sha256"}:
                    raise ValueError("Invalid submission")
                return self._submit(body, policy)
            if set(body) != (
                {"op", "sha256", "key"}
                if op in ("approve", "reject")
                else {"op", "sha256"}
            ):
                raise ValueError("Invalid review")
            item = self._items.get(digest)
            if item is None:
                raise Conflict()
            if op == "inspect":
                return dict(item, stale=item["policy"] != str(policy))
            if item["state"] != "pending":
                raise Conflict()
            if op == "withdraw":
                self._decide(item, op, role, "withdrawn")
                return {"recorded": True}
            self._check_key(body["key"])
            self._verify(item, policy)
            if op == "reject":
                self._decide(item, op, role, "rejected")
            else:
                workflow = _compile(item["text"])
                # Consume before dispatch. A failure cannot reopen the decision.
                self._decide(item, op, role, "approved")
                item["execution"] = "failed"
                try:
                    run = workflow.run({}).unwrap()
                    if run.status == "completed":
                        item.update(
                            execution="completed",
                            nodes=list(run.completed_nodes),
                            run=run.run_id,
                        )
                except Exception:
                    # Never return exception text or retry a terminal decision.
                    return {"recorded": True}
            return {"recorded": True}

    def _check_key(self, key: object) -> None:
        """Both review flows consume the same attempt budget under the request lock."""
        if not self._remaining:
            raise DurableError("FORBIDDEN")
        if (
            not isinstance(key, str)
            or len(key) > 64
            or not key.isascii()
            or not secrets.compare_digest(self._key, key)
        ):
            self._remaining -= 1
            raise DurableError("FORBIDDEN")

    def _decide(self, item: dict[str, Any], action: str, role: str, state: str) -> None:
        decided = _now()
        if self._receipts is not None:
            # Publication can succeed even if the directory sync fails. Never retry.
            item.update(state="unresolved")
            try:
                self._receipts.record(
                    item["sha256"], item["policy"], action, role, decided
                )
            except (OSError, ValueError, NotImplementedError) as exc:
                raise Conflict() from exc
        item.update(state=state, decided=decided)

    def _verify(self, item: dict[str, Any], policy: int) -> None:
        proposal = prepare_review(
            dict(op="prepare", text=item["text"], version=item["version"]),
            self._scope[0],
            self.review_workspace,
            policy,
        )
        if item["sha256"] != proposal["sha256"]:
            raise Conflict()

    def _submit(self, body: dict[str, Any], policy: int) -> dict[str, Any]:
        self._verify(body, policy)
        digest = body["sha256"]
        if digest not in self._items:
            name = json.loads(body["text"])["name"]
            if len(self._items) >= 32 or any(
                (row["name"], row["version"]) == (name, body["version"])
                for row in self._items.values()
            ):
                raise Conflict()
            _compile(body["text"])
            self._items[digest] = dict(
                name=name,
                version=body["version"],
                text=body["text"],
                sha256=digest,
                policy=str(policy),
                submitted=_now(),
                state="pending",
                execution="none",
            )
        return dict(state=self._items[digest]["state"], sha256=digest)
