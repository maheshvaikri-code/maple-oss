"""Live route authorization against an isolated PostgreSQL authority."""

from dataclasses import replace
from uuid import uuid4

import pytest

from maple.durable.db import Database, DurableError
from maple.durable.registry import Registry, _retire_route, _route_live

pytestmark = pytest.mark.durable

_LOCAL = "maple_test_worker"
_PEER = "maple_test_client"
_CAP = "echo@1"


@pytest.fixture
def local(durable_db: Database) -> Registry:
    workspace = f"route-{uuid4().hex}"
    for user in (_LOCAL, _PEER):
        durable_db.grant(user, workspace, "worker", _CAP)
    return Registry(replace(durable_db, user=_LOCAL), workspace)


@pytest.fixture
def peer(local: Registry) -> Registry:
    return Registry(replace(local.db, user=_PEER), local.workspace)


@pytest.mark.parametrize("principal", [_LOCAL, _PEER])
def test_route_checks_current_grant_and_expiry(
    durable_db: Database, local: Registry, peer: Registry, principal: str
) -> None:
    token = local.register(_LOCAL, [_CAP])
    peer.register(_PEER, [_CAP])

    def live() -> bool:
        return _route_live(local, _LOCAL, token, _PEER, _CAP)

    assert live()
    with durable_db._transaction() as cur:
        cur.execute(
            "UPDATE maple_v1.grants SET capability='other' "
            "WHERE workspace=%s AND principal=%s AND capability=%s",
            (local.workspace, principal, _CAP),
        )
    assert not live()
    durable_db.grant(principal, local.workspace, "worker", _CAP)
    assert live()
    with durable_db._transaction() as cur:
        cur.execute(
            "UPDATE maple_v1.agents SET expires_at=clock_timestamp() "
            "WHERE workspace=%s AND agent_id=%s",
            (local.workspace, principal),
        )
    assert not live()


def test_route_fences_replaced_owner_and_foreign_sessions(
    local: Registry, peer: Registry
) -> None:
    old = local.register(_LOCAL, [_CAP])
    peer.register(_PEER, [_CAP])
    local.withdraw(_LOCAL, old)
    current = local.register(_LOCAL, [_CAP])
    assert not _route_live(local, _LOCAL, old, _PEER, _CAP)
    assert not _route_live(peer, _LOCAL, current, _PEER, _CAP)
    assert _route_live(local, _LOCAL, current, _LOCAL, _CAP)
    assert _route_live(local, _LOCAL, current, _PEER, _CAP)


def test_route_refuses_aliases_and_cross_workspace_peers(
    durable_db: Database, local: Registry, peer: Registry
) -> None:
    token = local.register(_LOCAL, [_CAP])
    alias = peer.register("alias", [_CAP])
    other = replace(peer, workspace=f"route-{uuid4().hex}")
    durable_db.grant(_PEER, other.workspace, "worker", _CAP)
    other.register(_PEER, [_CAP])
    assert not _route_live(local, _LOCAL, token, _PEER, _CAP)
    assert not _route_live(local, _LOCAL, token, "alias", _CAP)
    assert not _route_live(peer, "alias", alias, _LOCAL, _CAP)


@pytest.mark.parametrize("missing", [_LOCAL, _PEER])
def test_route_requires_both_advertisements(
    durable_db: Database, local: Registry, peer: Registry, missing: str
) -> None:
    durable_db.grant(missing, local.workspace, "worker", "other")
    token = local.register(_LOCAL, ["other" if missing == _LOCAL else _CAP])
    peer.register(_PEER, ["other" if missing == _PEER else _CAP])
    assert not _route_live(local, _LOCAL, token, _PEER, _CAP)


def test_retirement_fences_old_token_even_after_regrant(
    durable_db: Database, local: Registry, peer: Registry
) -> None:
    token = local.register(_LOCAL, [_CAP])
    remote = peer.register(_PEER, [_CAP])
    with pytest.raises(DurableError, match="FORBIDDEN"):
        _retire_route(local.db, local.workspace, _LOCAL, _CAP)
    assert _route_live(local, _LOCAL, token, _PEER, _CAP)

    _retire_route(durable_db, local.workspace, _LOCAL, _CAP)
    with pytest.raises(DurableError, match="FORBIDDEN"):
        local.register(_LOCAL, [_CAP])
    assert not _route_live(peer, _PEER, remote, _LOCAL, _CAP)
    durable_db.grant(_LOCAL, local.workspace, "worker", _CAP)
    assert not _route_live(peer, _PEER, remote, _LOCAL, _CAP)
    current = local.register(_LOCAL, [_CAP])
    assert not _route_live(local, _LOCAL, token, _PEER, _CAP)
    assert _route_live(local, _LOCAL, current, _PEER, _CAP)


def test_retirement_rejects_mismatched_owner_and_missing_grant(
    durable_db: Database, local: Registry, peer: Registry
) -> None:
    alias = peer.register(_LOCAL, [_CAP])
    with pytest.raises(DurableError, match="STALE_AGENT"):
        _retire_route(durable_db, local.workspace, _LOCAL, _CAP)
    peer.withdraw(_LOCAL, alias)
    token = local.register(_LOCAL, [_CAP])
    with pytest.raises(DurableError, match="STALE_AGENT"):
        _retire_route(durable_db, local.workspace, _LOCAL, "missing")
    local.renew(_LOCAL, token)
