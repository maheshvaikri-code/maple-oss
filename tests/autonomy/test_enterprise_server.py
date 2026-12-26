"""Real, isolated mTLS and certificate-bound access tokens on loopback."""

from __future__ import annotations

import base64
import hashlib
import http.client
import json
import ssl
import time
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import urlsplit

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from maple.autonomy.approval import ApprovalRequest, InMemoryApprovalStore
from maple.autonomy.interactions import HumanInputRequest, InMemoryHumanInputStore
from maple.autonomy.server import WorkflowRegistry
from maple.core.result import Result
from tests.autonomy.test_server import _approval_request, _human_input_request
from tests.broker.test_secure_nats import issue_certs

jwt = pytest.importorskip("jwt")

from maple.autonomy.enterprise import EnterpriseRunServer  # noqa: E402
from maple.security.access_policy import AccessPolicy, Permission, Review  # noqa: E402
from maple.security.access_token import AccessTokens  # noqa: E402

DECIDE = "/v1/approvals/remote-approval/decide"
RESPOND = "/v1/interactions/remote-input/respond"


class Lab:
    port: int | None

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        issue_certs(folder)
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.tokens = AccessTokens(
            issuer="https://issuer.example",
            audience="maple",
            tenant="one",
            keys={"first": self.key.public_key()},
            active=lambda tenant, token_id: token_id not in self.blocked,
        )
        self.blocked: set[str] = set()
        self.logged: list[Permission] = []
        self.actors: list[str] = []
        self.grant = True
        self.record = True
        self.assignment: Review | None = Review("submitter", "worker", "reviewer")
        self.approvals = InMemoryApprovalStore()
        self.inputs = InMemoryHumanInputStore(authorizer=self)
        self.approvals.create(_approval_request()).unwrap()
        self.inputs.create(_human_input_request()).unwrap()
        self.policy = AccessPolicy(
            allowed=lambda p: self.grant and p.path[-1] != "unassigned",
            review=lambda p: self.assignment,
            audit=self.audit,
        )

    def approval(self) -> ApprovalRequest:
        record = self.approvals.get("remote-approval").unwrap()
        assert record is not None
        return record

    def authorize(
        self, actor_id: str, action: str, request: HumanInputRequest
    ) -> Result[bool, dict[str, Any]]:
        self.actors.append(actor_id)
        return Result.ok(True)

    def audit(self, permission: Permission) -> bool:
        self.logged.append(permission)
        return self.record

    def server(self, **options: Any) -> EnterpriseRunServer:
        return EnterpriseRunServer(
            WorkflowRegistry(),
            tokens=self.tokens,
            policy=self.policy,
            server_cert=self.folder / "server.pem",
            server_key=self.folder / "server.key",
            client_ca=self.folder / "ca.pem",
            approval_store=self.approvals,
            human_input_store=self.inputs,
            **options,
        )

    def token(self, **claims: Any) -> str:
        now = int(time.time())
        der = ssl.PEM_cert_to_DER_cert((self.folder / "alpha.pem").read_text())
        thumb = base64.urlsafe_b64encode(hashlib.sha256(der).digest()).rstrip(b"=")
        data = dict(
            iss="https://issuer.example",
            aud="maple",
            tenant="one",
            iat=now,
            exp=now + 300,
            sub="reviewer",
            jti="current",
            client_id="console",
            scope="approval:decide approval:read interaction:write health:read",
            cnf={"x5t#S256": thumb.decode()},
        )
        data.update(claims)
        encoded = jwt.encode(
            data, self.key, algorithm="RS256", headers={"kid": "first", "typ": "at+jwt"}
        )

        assert isinstance(encoded, str)
        return encoded

    def connection(self, client: str | None = "alpha") -> http.client.HTTPSConnection:
        context = ssl.create_default_context(cafile=str(self.folder / "ca.pem"))
        if client:
            context.load_cert_chain(
                self.folder / f"{client}.pem", self.folder / f"{client}.key"
            )
        return http.client.HTTPSConnection(
            "127.0.0.1", self.port, context=context, timeout=10
        )

    def call(
        self,
        token: str | None,
        path: str = "/healthz",
        body: object = None,
        client: str | None = "alpha",
    ) -> int:
        conn = self.connection(client)
        try:
            headers = {"Content-Type": "application/json"}
            if token:
                headers["Authorization"] = "Bearer " + token
            conn.request(
                "GET" if body is None else "POST",
                path,
                None if body is None else json.dumps(body),
                headers,
            )
            response = conn.getresponse()
            data = response.read()
            assert not token or token.encode() not in data
            return response.status
        finally:
            conn.close()


@pytest.fixture
def lab(tmp_path: Path) -> Iterator[Lab]:
    fixture = Lab(tmp_path)
    with fixture.server() as host:
        assert host.url.startswith("https://")
        fixture.port = urlsplit(host.url).port
        yield fixture


def test_bound_identity_and_live_revocation(lab: Lab) -> None:
    token = lab.token()
    with pytest.raises((OSError, http.client.HTTPException)):
        lab.call(token, client=None)
    assert lab.call(None) == 401
    assert lab.call(token, client="beta") == 401
    assert lab.call(lab.token(tenant="two")) == 401
    assert lab.call(lab.token(scope="agent:read")) == 403
    assert lab.call(token, "/v1/approvals/unassigned") == 403
    assert lab.call(token) == 200
    lab.blocked.add("current")
    assert lab.call(token) == 401
    lab.blocked.clear()
    lab.tokens.replace_keys({"second": lab.key.public_key()})
    assert lab.call(token) == 401
    assert len(lab.logged) == 1


def test_decision_denials_leave_pending_and_review_is_attributed(lab: Lab) -> None:
    token = lab.token()
    body = {"approved": True}
    for actor in ("worker", "submitter", "different"):
        assert lab.call(lab.token(sub=actor), DECIDE, body) == 403
    assert lab.call(token, DECIDE, dict(body, actor_id="operator")) == 403
    assert lab.call(token, DECIDE, dict(body, edited_arguments={"value": 2})) == 403
    lab.record = False
    assert lab.call(token, DECIDE, body) == 403
    assert lab.approval().status == "pending"
    lab.record = True
    assert lab.call(token, DECIDE, body) == 200
    decision = lab.approval().decision
    assert decision is not None and decision.approved
    assert lab.logged[-1].subject == "reviewer"
    assert lab.logged[-1].path == tuple(DECIDE.strip("/").split("/"))


def test_actor_binding_and_changed_permission(lab: Lab) -> None:
    token = lab.token()
    body = {"response": {"confirmed": True}}
    assert lab.call(token, RESPOND, dict(body, actor_id="someone")) == 403
    lab.grant = False
    assert lab.call(token, RESPOND, body) == 403
    assert not lab.actors
    lab.grant = True
    assert lab.call(token, RESPOND, body) == 200
    assert lab.actors == ["reviewer"]


def test_duplicate_authorization_is_denied(lab: Lab) -> None:
    conn = lab.connection()
    try:
        conn.putrequest("GET", "/healthz")
        for _ in range(2):
            conn.putheader("Authorization", "Bearer " + lab.token())
        conn.endheaders()
        assert conn.getresponse().status == 401
        assert not lab.logged
    finally:
        conn.close()


def test_no_legacy_configuration(tmp_path: Path) -> None:
    fixture = Lab(tmp_path)
    with pytest.raises((TypeError, ValueError)):
        fixture.server(auth_token="local")
    (tmp_path / "ca.pem").write_bytes(b"invalid")
    with pytest.raises((ValueError, ssl.SSLError)):
        fixture.server()


def test_revocation_at_body_boundary_blocks_mutation(tmp_path: Path) -> None:
    fixture = Lab(tmp_path)

    def withdraw(permission: Permission) -> bool:
        fixture.blocked.add("current")
        return True

    fixture.policy = AccessPolicy(
        allowed=withdraw, review=lambda p: fixture.assignment, audit=fixture.audit
    )
    with fixture.server() as host:
        fixture.port = urlsplit(host.url).port
        assert fixture.call(fixture.token(), DECIDE, {"approved": True}) == 401
        assert fixture.approval().status == "pending"
        assert not fixture.logged


def test_deny_missing_owner_and_preserve_rejection(lab: Lab) -> None:
    review = lab.assignment
    lab.assignment = None
    assert lab.call(lab.token(), DECIDE, {"approved": False}) == 403
    lab.assignment = review
    assert lab.call(lab.token(), DECIDE, {"approved": False}) == 200
    decision = lab.approval().decision
    assert decision is not None and decision.approved is False


def test_no_ambiguous_body_or_identity_fields(lab: Lab) -> None:
    conn = lab.connection()
    try:
        conn.request(
            "POST",
            RESPOND,
            '{"actor_id":"other","actor_id":"reviewer","response":{"confirmed":true}}',
            {
                "Authorization": "Bearer " + lab.token(),
                "Content-Type": "application/json",
            },
        )
        assert conn.getresponse().status == 400
        assert not lab.actors
    finally:
        conn.close()


@pytest.mark.parametrize("action", ["resume", "cancel"])
def test_post_does_not_drain_verified_body_twice(lab: Lab, action: str) -> None:
    from unittest.mock import patch

    from maple.autonomy.server import _RequestHandler

    token = lab.token(scope=f"agent:{action}")
    with patch.object(_RequestHandler, "_discard_bounded_request_body") as drain:
        # The unconfigured registry returns 503 without a second socket read.
        assert lab.call(token, f"/v1/agents/demo/runs/run1/{action}", {}) == 503
        drain.assert_not_called()


@pytest.mark.parametrize("variant", ["types", "signed", "separators", "duplicate"])
def test_invalid_framing_leaves_request_pending(lab: Lab, variant: str) -> None:
    conn = lab.connection()
    data = b'{"approved":true}'
    size = str(len(data))
    try:
        conn.putrequest("POST", DECIDE)
        conn.putheader("Authorization", "Bearer " + lab.token())
        conn.putheader("Content-Type", "application/json")
        if variant == "types":
            conn.putheader("Content-Type", "text/plain")
        if variant == "duplicate":
            conn.putheader("Content-Length", size)
        lengths = {"signed": "+" + size, "separators": "_".join(size)}
        conn.putheader("Content-Length", lengths.get(variant, size))
        conn.endheaders(data)
        response = conn.getresponse()
        assert response.status == 400
        assert lab.approval().status == "pending"
        assert not lab.logged
    finally:
        conn.close()
