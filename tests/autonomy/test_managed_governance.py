"""Managed approval admission on the enterprise HTTPS listener."""

from __future__ import annotations

import secrets
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator
from urllib.parse import urlsplit

from maple.security.access_policy import Review
from maple.security.governance import AuditJournal, Grant, ManagedPolicy, Rule
from tests.autonomy.test_enterprise_server import DECIDE, Lab


@contextmanager
def _listener(
    folder: Path, *, tenant: str = "one", capacity: int = 10
) -> Iterator[tuple[Lab, AuditJournal]]:
    lab = Lab(folder)
    journal = AuditJournal(
        folder / "audit.sqlite",
        tenant=tenant,
        key=secrets.token_bytes(32),
        retention_seconds=3600,
        capacity=capacity,
    )
    grant = Grant(
        "reviewer",
        "console",
        "approver",
        "review",
        "restricted",
        int(time.time()) + 300,
    )
    rule = Rule(
        "approver",
        "POST",
        tuple(DECIDE.strip("/").split("/")),
        "approval:decide",
        "review",
        "restricted",
    )
    lab.policy = ManagedPolicy(
        tenant=tenant,
        version=1,
        grants=(grant,),
        rules=(rule,),
        review=lambda permission: lab.assignment,
        journal=journal,
    )
    with lab.server() as host:
        lab.port = urlsplit(host.url).port
        yield lab, journal


def test_listener_rejects_foreign_policy_without_cross_tenant_evidence(
    tmp_path: Path,
) -> None:
    # The listener authenticates tenant one despite a tenant two policy.
    with _listener(tmp_path, tenant="two") as (lab, journal):
        assert lab.call(lab.token(), DECIDE, {"approved": True}) == 403
        assert lab.approval().status == "pending"
        assert journal.snapshot() == ()


def test_listener_requires_independent_review(tmp_path: Path) -> None:
    with _listener(tmp_path) as (lab, journal):
        token = lab.token()
        body = {"approved": True}
        assert lab.call(lab.token(tenant="two"), DECIDE, body) == 401
        assert journal.snapshot() == ()
        assert lab.call(lab.token(client_id="other"), DECIDE, body) == 403
        assignment = lab.assignment
        lab.assignment = Review("reviewer", "worker", "reviewer")
        assert lab.call(token, DECIDE, body) == 403
        assert lab.approval().status == "pending"

        lab.assignment = assignment
        assert lab.call(token, DECIDE, body) == 200
        decision = lab.approval().decision
        assert decision is not None and decision.approved
        records = journal.snapshot()
        outcomes = [row.outcome for row in records]
        assert outcomes == ["denied", "denied", "allowed"]
        assert not records[1].reviewed
        assert records[2].reviewed
        assert records[2].classification == "restricted"


def test_listener_full_journal_blocks_approval_and_preserves_evidence(
    tmp_path: Path,
) -> None:
    with _listener(tmp_path, capacity=1) as (lab, journal):
        body = {"approved": True}
        assert lab.call(lab.token(sub="other"), DECIDE, body) == 403
        retained = journal.snapshot()
        assert len(retained) == 1 and retained[0].outcome == "denied"

        assert lab.call(lab.token(), DECIDE, body) == 403
        assert lab.approval().status == "pending"
        assert journal.snapshot() == retained
