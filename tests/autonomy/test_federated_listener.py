"""Federated identities on the loopback enterprise approval endpoint."""

from pathlib import Path
from time import time
from unittest.mock import Mock
from urllib.parse import urlsplit

from maple.security._distributed_policy import DistributedPolicy
from maple.security._federation import FederatedTokens
from maple.security.governance import AuditJournal, Grant, Rule
from tests.autonomy.test_enterprise_server import DECIDE, Lab


def test_federated_reviewer_and_live_policy(tmp_path: Path) -> None:
    import secrets

    lab = Lab(tmp_path)
    issuer = "https://issuer.example"
    lab.tokens = FederatedTokens(
        tenant="one",
        audience="maple",
        issuers={issuer: lab.tokens},
        bindings={(issuer, "employee", "external"): ("reviewer", "console")},
    )
    authority = Mock(tenant="one")
    grants = (
        Grant(
            "reviewer", "console", "lead", "billing", "restricted", int(time()) + 120
        ),
    )
    rules = (
        Rule(
            "lead",
            "POST",
            tuple(DECIDE.strip("/").split("/")),
            "approval:decide",
            "billing",
            "restricted",
        ),
    )
    authority.current.return_value = (1, grants, rules)
    authority.acknowledge.return_value = True
    journal = AuditJournal(
        tmp_path / "journal",
        tenant="one",
        key=secrets.token_bytes(32),
        retention_seconds=120,
    )
    lab.policy = DistributedPolicy(
        authority=authority,
        node="east",
        journal=journal,
        review=lambda p: lab.assignment,
    )
    with lab.server() as host:
        lab.port = urlsplit(host.url).port
        body = {"approved": True}
        assert lab.call(lab.token(), DECIDE, body) == 401
        token = lab.token(sub="employee", client_id="external")
        authority.current.side_effect = [(1, grants, rules), (2, (), ())]
        assert lab.call(token, DECIDE, body) == 403
        assert lab.approval().status == "pending"
        authority.acknowledge.assert_called_once_with(
            version=2, node="east", allowed=False
        )
        authority.current.side_effect = None
        authority.current.return_value = (3, grants, rules)
        assert lab.call(token, DECIDE, body) == 200
        assert lab.approval().decision is not None
        assert [(r.version, r.outcome, r.reviewed) for r in journal.snapshot()] == [
            (2, "denied", False),
            (3, "allowed", True),
        ]
