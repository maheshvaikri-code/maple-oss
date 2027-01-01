"""Private task consumers. Authenticate the channel and principal before entry."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from maple._http_contract import decode_object
from maple.agent_harness import AgentHarness
from maple.autonomy.workflow import NodeHandler, WorkflowContext
from maple.core.mailbox import (
    PeerBinding,
    decode_message,
    encode_message,
    plan_delivery,
)
from maple.core.message import Message
from maple.durable import Database, DurableError
from maple.durable.graph_runtime import Deployment
from tools._production_manifest import Bundle
from tools._production_service import event

if TYPE_CHECKING:
    from maple.adapters.a2a_adapter import A2AAdapter


@dataclass(frozen=True, repr=False)
class TaskRoute:
    """Construct from a trusted manifest and independently configured host scope."""

    db: Database
    bundle: Bundle
    capability: str
    tenant: str
    workspace: str
    peer: PeerBinding
    harness: AgentHarness

    def __post_init__(self) -> None:
        item = self.bundle.select(self.capability)
        if (
            self.bundle.tenant != self.tenant
            or self.bundle.workspace != self.workspace
            or item.workspace != self.workspace
        ):
            raise PermissionError("Task scope mismatch")

    def _deliver(self, source: str, key: str, text: str, evidence: bytes) -> str:
        if type(text) is not str or not text.strip() or len(text.encode()) > 4096:
            raise ValueError("Invalid task content")
        return event(
            self.db,
            self.bundle.select(self.capability),
            source,
            key,
            {"task": text, "evidence": hashlib.sha256(evidence).hexdigest()},
        )

    def reviewed(self, principal: str, uid: str) -> str:
        """Only the original runner can forward the independently released result."""
        tenant, actor = self.harness._grant(principal, "runner")
        if tenant != self.tenant:
            raise PermissionError("Wrong tenant")
        run = self.harness.replay(principal, uid)
        if (
            run["status"] != "completed"
            or run["actor"] != actor
            or run["reviewer"] in (None, actor)
        ):
            raise PermissionError("Approved own run required")
        proof = [tenant, actor, uid, run["revision"], run["reviewer"]]
        return self._deliver(
            "agent-harness", uid, run["frames"][-1]["text"], json.dumps(proof).encode()
        )

    def mailbox(self, authenticated_domain: str, raw: bytes) -> str:
        return self._request(authenticated_domain, decode_message(raw))

    def _request(self, domain: str, msg: Message) -> str:
        plan_delivery(msg, binding=self.peer, authenticated_domain=domain)
        if msg.message_type != "TASK_REQUEST" or "packet" in msg.payload:
            raise ValueError("Expected a text task request")
        # The committed graph inputs include a digest of the complete envelope.
        # Changed subject, timestamp or routing under an existing ID must conflict.
        return self._deliver(
            "mailbox",
            f"{self.peer.remote.domain}:{msg.message_id}",
            msg.payload["body"],
            encode_message(msg),
        )

    def a2a(self, adapter: A2AAdapter, authenticated_domain: str, raw: bytes) -> str:
        """Accept only a MAPLE envelope carried by an explicitly routed A2A task."""
        if type(raw) is not bytes or len(raw) > 65536:
            raise ValueError("Invalid carrier")
        data = decode_object(raw, max_depth=6)
        task = data.get("task")
        if (
            data.keys() != {"id", "sender", "receiver", "task"}
            or type(task) is not dict
            or task.keys() != {"type", "parameters"}
            or task["type"] != "TASK_REQUEST"
            or type(task["parameters"]) is not dict
            or task["parameters"].keys() != {"envelope"}
            or type(task["parameters"]["envelope"]) is not str
        ):
            raise ValueError("Invalid carrier")
        if (
            type(data["id"]) is not str
            or data["sender"] != self.peer.remote_gateway
            or data["receiver"] != self.peer.local_gateway
            or adapter.maple_agent.agent_id != self.peer.local_gateway
        ):
            raise PermissionError("Carrier mismatch")
        carrier = adapter.translate_from_a2a(data)
        msg = decode_message(carrier.payload["envelope"])
        if carrier.message_id != msg.message_id:
            raise PermissionError("Carrier mismatch")
        return self._request(authenticated_domain, msg)


def triage_manifest(tenant: str, workspace: str, version: str) -> dict[str, Any]:
    """A fixed pure graph. No tool calls or execution of submitted text."""
    graph = dict(
        version=1,
        name="triage",
        entry="validate",
        inputs=["task", "evidence"],
        state={
            "task": "string",
            "evidence": "string",
            "valid": "boolean",
            "queue": "string",
        },
        nodes={
            "validate": {"next": "classify", "writes": ["valid"]},
            "classify": {"next": "__end__", "writes": ["queue"]},
        },
        required_stages=["node.enter"],
    )
    rule = dict(
        id="invalid",
        stage="node.enter",
        target="classify",
        effect="deny",
        when=dict(key="valid", op="eq", value=False),
    )
    policy = dict(
        schema=1, tenant="studio", revision="r1", stages=["node.enter"], rules=[rule]
    )
    doc = dict(graph=graph, policy=policy, positions={}, effects=[])
    release = dict(document=doc, version=version, implementation="task-triage-1")
    return dict(schema=1, tenant=tenant, workspace=workspace, deployments=[release])


def triage_handlers(item: Deployment) -> dict[str, NodeHandler]:
    """Check the complete host implementation pin before worker registration."""
    profile = triage_manifest(
        item.workspace, item.workspace, item.capability.split("@")[1]
    )
    expected = Deployment(workspace=item.workspace, **profile["deployments"][0])
    if item.plan.fingerprint != expected.plan.fingerprint:
        raise DurableError("PLAN_MISMATCH")

    def validate(ctx: WorkflowContext) -> dict[str, bool]:
        text = ctx.state["task"]
        return {
            "valid": bool(
                text.strip()
                and len(text.encode()) <= 4096
                and re.fullmatch("[a-f0-9]{64}", ctx.state["evidence"])
            )
        }

    def classify(ctx: WorkflowContext) -> dict[str, str]:
        text = ctx.state["task"].casefold()
        if re.search(r"\b(access|permission|security)\b", text):
            return {"queue": "security"}
        if re.search(r"\b(billing|invoice|payment)\b", text):
            return {"queue": "finance"}
        return {"queue": "general"}

    return {"validate": validate, "classify": classify}
