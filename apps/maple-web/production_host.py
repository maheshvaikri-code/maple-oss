"""Private, deliberate handoff of reviewed Web records to one registered graph."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from threading import Lock
from time import monotonic

from fleet_access import Access
from fleet_runs import Runs
from network_relay import Relay

from maple.durable import Database
from tools._production_manifest import Bundle
from tools._production_service import event

__all__ = ["WebHost"]

_TOPICS = ("billing", "access", "delivery")


@dataclass(frozen=True, repr=False)
class WebHost:
    """Host-selected stores, identity and release. Never bind to a lab listener."""

    authority: Access
    runs: Runs
    relay: Relay
    sender: Database
    bundle: Bundle
    workspace: str
    capability: str
    actor: str

    def __post_init__(self) -> None:
        plan = self.bundle.select(self.capability)
        if (
            self.workspace != self.bundle.workspace
            or plan.workspace != self.workspace
            or plan.document["graph"]["inputs"] != ["question"]
            or self.sender.user == self.runs.db.user
        ):
            raise ValueError("Expected a dedicated, scoped question release")

    def _authorize(self, token: str, action: str = "read") -> str:
        tenant, actor, role = self.authority.authenticate(token, action)
        if (tenant, actor, role) != (self.bundle.tenant, self.actor, "runner"):
            raise PermissionError("Unbound Web identity")
        return tenant

    def confirm_network(
        self, reviewer_token: str, uid: str, revision: int, fingerprint: str
    ) -> Callable[[str, str], str]:
        """Use only in a separate reviewer session. Return a one-use host action."""
        tenant, reviewer, role = self.authority.authenticate(reviewer_token, "decide")
        deployment = self.bundle.select(self.capability)
        if (
            tenant != self.bundle.tenant
            or role != "reviewer"
            or reviewer == self.actor
            or type(uid) is not str
            or type(revision) is not int
            or type(fingerprint) is not str
            or deployment.plan.fingerprint != fingerprint
        ):
            raise PermissionError("Expected independent confirmation of the release")
        self._network_question(tenant, uid, revision)
        expires = monotonic() + 30
        lock = Lock()
        used = False

        def deliver(token: str, job_id: str) -> str:
            nonlocal used
            with lock:
                if (
                    used
                    or monotonic() >= expires
                    or type(job_id) is not str
                    or job_id != uid
                ):
                    raise PermissionError("Expected fresh, matching confirmation")
                used = True
            self._authorize(token)
            question = self._network_question(tenant, uid, revision)
            if (
                self.authority.authenticate(reviewer_token, "decide")
                != (tenant, reviewer, role)
                or monotonic() >= expires
            ):
                raise PermissionError("Reviewer authorization expired")
            return self._submit(token, "web.network", uid, question)

        return deliver

    def _network_question(self, tenant: str, uid: str, revision: int) -> str:
        """Read the relay's committed decision, never an incoming job body."""
        if type(uid) is not str or not re.fullmatch("[a-f0-9]{32}", uid):
            raise ValueError("Expected relay identifier")
        snapshot = self.relay.snapshot(tenant)
        job = next((row for row in snapshot["jobs"] if row["id"] == uid), None)
        if (
            snapshot["paused"]
            or not job
            or job["actor"] != self.actor
            or job["revision"] != revision
            or job["state"] != "completed"
            or job["topic"] not in _TOPICS
            or job["release"] != snapshot["release"]
        ):
            raise PermissionError("Expected current, approved network job")
        return f"Explain the next support steps for a {job['topic']} referral."

    def fleet(self, token: str, uid: str) -> str:
        """Load digest-checked frames and require an independent approval."""
        tenant = self._authorize(token)
        job = self.runs.get(tenant, uid)
        decision = job["decision"]
        if (
            job["actor"] != self.actor
            or job["status"] != "completed"
            or job["approved"] is not True
            or job["score"] != 10000
            or not decision
            or decision["approved"] is not True
            or decision["actor"] == self.actor
            or job["workflow"] not in ("support", "escalation")
        ):
            raise PermissionError("Expected independently approved Fleet run")
        topic = job["frames"][-1]["state"]["topic"]
        if topic not in _TOPICS:
            raise ValueError("Unsupported topic")
        question = f"List follow-up checks for a {topic} {job['workflow']} case."
        return self._submit(token, "web.fleet", job["id"], question)

    def _submit(self, token: str, source: str, uid: str, question: str) -> str:
        # Reauthorize after potentially expensive frame verification.
        self._authorize(token, "submit")
        return event(
            self.sender,
            self.bundle.select(self.capability),
            source,
            uid,
            {"question": question},
        )
