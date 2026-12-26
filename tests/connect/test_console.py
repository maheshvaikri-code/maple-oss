"""Local signed identities and actual WSGI calls through the journal."""

import io
import json
import time
from pathlib import Path
from typing import Any, Tuple
from unittest.mock import patch

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from maple.connect import (
    ConnectError,
    DistributedConnectorManager,
    Federation,
    Operation,
    OperationsConsole,
    OperationsJournal,
    RegionalRouter,
    SQLiteControlStore,
)

ISSUER = "https://id.example.invalid"
ORIGIN = "https://127.0.0.1:4433"
NAME = "lab.read"


@pytest.fixture(scope="module")
def key() -> Any:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def token(key: Any, subject: str = "operator", **kwargs: Any) -> str:
    jwt = pytest.importorskip("jwt")
    now = int(time.time())
    headers = kwargs.pop("headers", {"typ": "at+jwt", "kid": "one"})
    claims = dict(
        iss=ISSUER,
        aud="console",
        iat=now,
        nbf=now,
        exp=now + 300,
        sub=subject,
        tenant="org",
        role="operator",
    )
    claims.update(kwargs)
    return str(jwt.encode(claims, key, algorithm="RS256", headers=headers))


def ids(key: Any) -> Federation:
    return Federation(
        "console",
        {(ISSUER, "one"): key.public_key()},
        {
            (ISSUER, role, "org"): ("actor-" + role, role)
            for role in ("viewer", "operator", "auditor")
        },
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"aud": "unknown"},
        {"aud": ["console", "other"]},
        {"iss": "https://other.invalid"},
        {"tenant": "other"},
        {"exp": 1},
        {"exp": 2**36},
        {"iat": True},
        {"nbf": 2**36},
        {"sub": "unknown"},
        {"headers": {"kid": "other", "typ": "at+jwt"}},
        {"headers": {"kid": "one", "typ": "JWT"}},
        {"headers": {"kid": "one", "typ": "at+jwt", "jku": "https://example.invalid"}},
    ],
)
def test_invalid_token(key: Any, changes: Any) -> None:
    with pytest.raises(ConnectError, match="denied") as exc:
        ids(key).authenticate(token(key, **changes), "org")
    assert exc.value.__context__ is None


def test_pin_and_tenant(key: Any) -> None:
    f = ids(key)
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    for raw, tenant in [
        (token(other), "org"),
        (token(key), "another"),
        ("bad", "org"),
        ("a" * 16385, "org"),
    ]:
        with pytest.raises(ConnectError, match="denied"):
            f.authenticate(raw, tenant)
    assert f.authenticate(token(key, "viewer"), "org") == ("actor-viewer", "viewer")
    with pytest.raises(ConnectError, match="invalid"):
        Federation("console", {(ISSUER, "one"): key}, {})


@pytest.fixture
def app(tmp_path: Path, key: Any) -> OperationsConsole:
    store = SQLiteControlStore(tmp_path / "control")
    store.initialize()
    journal = OperationsJournal(store)
    journal.initialize()
    manager = DistributedConnectorManager(
        "org", store, audit=journal.sink("west", {NAME: 120})
    )
    manager.install(
        Operation(NAME, "Fixture", (), lambda *a: True, False),
        {"reader": {}},
        deployment="test",
        allow_custom=True,
    )
    router = RegionalRouter("org", store, {"west": manager}, lambda region: True)
    router.configure(["west"])
    router.call("reader", NAME, {})
    return OperationsConsole(manager, router, journal, ids(key), origin=ORIGIN)


def request(
    app: OperationsConsole,
    raw: str,
    path: str = "/snapshot",
    body: bytes = b"",
    **kwargs: Any,
) -> Tuple[int, Any]:
    route, _, query = path.partition("?")
    env = {
        "maple.token": raw,
        "wsgi.url_scheme": "https",
        "wsgi.input": io.BytesIO(body),
        "HTTP_HOST": ORIGIN[8:],
        "HTTP_ORIGIN": ORIGIN,
        "REQUEST_METHOD": "POST" if body else "GET",
        "PATH_INFO": route,
        "QUERY_STRING": query,
        "CONTENT_TYPE": "application/json",
        "CONTENT_LENGTH": str(len(body)),
    }
    env.update(kwargs)
    response = []
    data = b"".join(
        app(env, lambda status, headers: response.append((status, dict(headers))))
    )
    code, headers = response[0]
    assert headers["Cache-Control"] == "no-store"
    assert raw.encode() not in data
    return int(code.split()[0]), (
        json.loads(data) if headers["Content-Type"] == "application/json" else data
    )


def test_roles(app: OperationsConsole, key: Any) -> None:
    viewer, operator, auditor = [
        token(key, s) for s in ("viewer", "operator", "auditor")
    ]
    for raw in [viewer, operator, auditor]:
        assert request(app, raw, "/")[0] == 200
    assert request(app, viewer)[1]["usage"] is None
    assert request(app, auditor)[1]["usage"]["cost_micros"] == "120"
    assert request(app, operator, "/events?after=0")[0] == 403
    assert request(app, auditor, "/events?after=0")[1]["events"][0]["actor"] == "reader"
    assert request(app, auditor, "/events?after=-1")[0] == 400
    assert request(app, "invalid", HTTP_AUTHORIZATION=operator)[0] == 403
    assert request(app, viewer, HTTP_HOST="other")[0] == 403
    assert request(app, viewer, HTTP_SEC_FETCH_SITE="cross-site")[0] == 403
    for raw in [viewer, auditor]:
        snapshot = request(app, raw)[1]
        assert not snapshot["csrf"] and "version" not in snapshot["operations"][0]
        assert request(app, raw, "/change", b"{}")[0] == 403


def test_csrf_cas_audit(app: OperationsConsole, key: Any) -> None:
    raw = token(key)
    snapshot = request(app, raw)[1]
    csrf = snapshot["csrf"]
    payload = dict(
        operation=NAME, enabled=False, expected=snapshot["operations"][0]["version"]
    )
    body = json.dumps(payload).encode()

    def edit(data: bytes = body, **kwargs: Any) -> int:
        return request(app, raw, "/change", data, HTTP_X_MAPLE_CSRF=csrf, **kwargs)[0]

    assert request(app, raw, "/change", body)[0] == 403
    assert (
        request(app, token(key, jti="second"), "/change", body, HTTP_X_MAPLE_CSRF=csrf)[
            0
        ]
        == 403
    )
    assert edit(HTTP_ORIGIN="https://other.invalid") == 403
    assert edit(CONTENT_TYPE="text/plain") == 400
    assert edit(b"x" * 2049) == 413
    assert edit(body[:-1] + b',"enabled":true}') == 400
    assert edit(json.dumps(dict(payload, enabled=1)).encode()) == 400
    assert edit() == 200
    assert edit() == 409
    assert request(app, raw)[1]["operations"][0]["enabled"] is False
    events = request(app, token(key, "auditor"), "/events?after=2")[1]["events"]
    assert [e["event"] for e in events] == ["start", "success", "start", "denied"]
    assert all(
        e["actor"] == "actor-operator"
        and e["operation"] == NAME
        and e["region"] == "admin.pause"
        for e in events
    )


def test_fail_before_change(app: OperationsConsole, key: Any) -> None:
    raw = token(key)
    data = request(app, raw)[1]
    body = json.dumps(
        dict(operation=NAME, enabled=False, expected=data["operations"][0]["version"])
    ).encode()
    with patch.object(app._journal, "_admin_sink", side_effect=RuntimeError("private")):
        assert request(app, raw, "/change", body, HTTP_X_MAPLE_CSRF=data["csrf"]) == (
            503,
            {},
        )
    assert request(app, raw)[1]["operations"][0]["enabled"]


def test_lost_terminal_ack_is_not_replayed(app: OperationsConsole, key: Any) -> None:
    raw = token(key)
    data = request(app, raw)[1]
    body = json.dumps(
        dict(operation=NAME, enabled=False, expected=data["operations"][0]["version"])
    ).encode()
    record = app._journal._admin_sink(False)

    def fail_terminal(*args: Any) -> None:
        if args[3] == "success":
            raise RuntimeError("private")
        record(*args)

    with patch.object(app._journal, "_admin_sink", return_value=fail_terminal):
        assert request(app, raw, "/change", body, HTTP_X_MAPLE_CSRF=data["csrf"]) == (
            503,
            {},
        )
    assert not request(app, raw)[1]["operations"][0]["enabled"]
    assert app._journal.report("org")["incomplete"] == 1
    assert request(app, raw, "/change", body, HTTP_X_MAPLE_CSRF=data["csrf"])[0] == 409


def test_same_subject_different_issuers(key: Any) -> None:
    second = "https://second.example.invalid"
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    federation = Federation(
        "console",
        {(ISSUER, "one"): key.public_key(), (second, "one"): other.public_key()},
        {
            (ISSUER, "shared", "org"): ("local-a", "viewer"),
            (second, "shared", "org"): ("local-b", "auditor"),
        },
    )
    assert federation.authenticate(token(key, "shared"), "org") == ("local-a", "viewer")
    assert federation.authenticate(token(other, "shared", iss=second), "org") == (
        "local-b",
        "auditor",
    )
    with pytest.raises(ConnectError, match="denied"):
        federation.authenticate(token(key, "shared", iss=second), "org")
