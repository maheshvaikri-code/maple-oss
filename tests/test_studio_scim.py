"""Exercise the SCIM subset against an isolated directory with synthetic identities."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import pytest

from tools._studio_directory import Directory
from tools._studio_scim import Scim

pytestmark = pytest.mark.skipif(os.name != "posix", reason="Private POSIX directory")

USERS = "/scim/v2/Users"
GROUPS = "/scim/v2/Groups"
CORE = "urn:ietf:params:scim:schemas:core:2.0:"
MESSAGE = "urn:ietf:params:scim:api:messages:2.0:"
USER: dict[str, Any] = dict(schemas=[CORE + "User"], userName="buyer")
GROUP: dict[str, Any] = dict(schemas=[CORE + "Group"], displayName="Purchasing")
ACTIVE = dict(op="Replace", path="active", value=False)
Setup = tuple[Directory, Scim, Scim]


@pytest.fixture
def setup(tmp_path: Path) -> Setup:
    tmp_path.chmod(0o700)
    directory = Directory(tmp_path / "accounts.db", "acme", create=True)

    def client(name: str) -> Scim:
        org = directory.change(
            "admin",
            directory.snapshot()["version"],
            dict(op="organization", name=name, workspace=name),
        )
        return Scim(directory, org)

    return directory, client("procurement"), client("finance")


def patch(*operations: dict[str, Any]) -> dict[str, Any]:
    return dict(schemas=[MESSAGE + "PatchOp"], Operations=list(operations))


def test_rejected_changes_are_atomic(setup: Setup) -> None:
    directory, client, other = setup
    _, user = client.handle("POST", USERS, USER)
    _, foreign = other.handle("POST", USERS, USER)
    _, group = client.handle("POST", GROUPS, GROUP)
    foreign_id = foreign["id"]
    bad = [{"value": foreign_id}]
    valid = [{"value": user["id"]}]
    before = directory.snapshot()
    new_user = dict(USER, userName="other")
    invalid_users: list[dict[str, Any]] = [
        {},
        {"userName": "a"},
        dict(new_user, schemas=[CORE + "Group"]),
        dict(new_user, role="author"),
        dict(new_user, operator="owner"),
        dict(new_user, active=1),
        dict(new_user, active=None),
        dict(new_user, org="acme"),
        dict(new_user, externalId="secret"),
        dict(new_user, schemas=[]),
        dict(new_user, userName=[]),
    ]
    for request in invalid_users:
        status, error = client.handle("POST", USERS, request)
        assert status == 400 and error["schemas"] == [MESSAGE + "Error"]
        assert error["status"] == "400" and "secret" not in str(error)
    invalid_members: list[object] = [
        bad,
        valid * 2,
        None,
        [{"value": []}],
        [{"value": user["id"], "role": "author"}],
    ]
    for members in invalid_members:
        assert (
            client.handle(
                "POST", GROUPS, dict(GROUP, displayName="new", members=members)
            )[0]
            == 400
        )
    for operation in (
        dict(ACTIVE, path="userName", value="renamed"),
        dict(ACTIVE, value=1),
        dict(ACTIVE, op="remove"),
        dict(ACTIVE, role="author"),
    ):
        path = USERS + "/" + user["id"]
        assert client.handle("PATCH", path, patch(operation))[0] == 400
        assert client.handle("PATCH", path, patch(ACTIVE, operation))[0] == 400
    toggle = patch(ACTIVE, dict(ACTIVE, value=True))
    assert client.handle("PATCH", USERS + "/" + user["id"], toggle)[0] == 400
    assert (
        client.handle(
            "PATCH",
            GROUPS + "/" + group["id"],
            patch(
                dict(op="add", path="members", value=valid),
                dict(op="replace", path="members", value=bad),
            ),
        )[0]
        == 400
    )
    for method, payload in (("DELETE", {}), ("GET", {}), ("PATCH", patch(ACTIVE))):
        assert client.handle(
            method, USERS + "/" + foreign_id, payload
        ) == client.handle(method, USERS + "/unknown", payload)
        assert client.handle(method, USERS + "/" + foreign_id, payload)[0] == 404
    assert other.handle("GET", GROUPS + "/" + group["id"], {})[0] == 404
    assert client.handle("GET", GROUPS + "/" + user["id"], {})[0] == 404
    assert client.handle("DELETE", USERS + "/" + user["id"] + "?bad", {})[0] == 400
    assert client.handle("PUT", USERS + "/" + user["id"], USER)[0] == 405
    assert directory.snapshot() == before


def test_scim_user_lifecycle(setup: Setup) -> None:
    directory, client, other = setup
    status, user = client.handle("POST", USERS, USER)
    assert status == 201 and user == dict(USER, id=user["id"], active=True)
    assert (
        directory.snapshot()["users"][0]["role"]
        == directory.snapshot()["users"][0]["operator"]
        == ""
    )
    assert client.handle("POST", USERS, dict(USER, userName="BUYER"))[0] == 409
    path = USERS + "/" + user["id"]
    for active in (False, True):
        expected = (200, dict(user, active=active))
        assert (
            client.handle("PATCH", path, patch(dict(ACTIVE, value=active))) == expected
        )
        assert client.handle("GET", path, {}) == expected
    assert other.handle("GET", USERS, {})[1]["totalResults"] == 0
    assert client.handle("DELETE", path, {}) == (204, {})
    assert client.handle("GET", path, {})[0] == 404
    assert client.handle("PATCH", path, patch(ACTIVE))[0] == 404
    assert client.handle("GET", USERS, {})[1]["Resources"] == []
    state = directory.snapshot()
    assert state["users"][0]["retired"] and state["audit"][0]["actor"] == "scim"


def test_group_members(setup: Setup) -> None:
    _, client, _ = setup
    uid = client.handle("POST", USERS, USER)[1]["id"]
    members = [dict(value=uid)]
    status, group = client.handle("POST", GROUPS, dict(GROUP, members=members))
    assert status == 201 and group == dict(GROUP, members=members, id=group["id"])
    path = GROUPS + "/" + group["id"]
    for operation, expected in (
        (dict(op="remove", path=f'members[value eq "{uid}"]'), []),
        (dict(op="add", path="members", value=members), members),
        (dict(op="remove", path="members", value=members), []),
        (dict(op="replace", path="members", value=members), members),
        (dict(op="remove", path="members"), []),
    ):
        assert client.handle("PATCH", path, patch(operation)) == (
            200,
            dict(group, members=expected),
        )
        assert client.handle("GET", path, {}) == (200, dict(group, members=expected))
    assert client.handle("DELETE", path, {}) == (204, {})
    assert client.handle("GET", path, {})[0] == 404


def test_filters_and_paging(setup: Setup) -> None:
    _, client, _ = setup
    for path, resource, name in (
        (USERS, USER, "userName"),
        (GROUPS, GROUP, "displayName"),
    ):
        _, first = client.handle("POST", path, resource)
        client.handle("POST", path, {**resource, name: "Other"})
        query = urlencode({"filter": f'{name} eq "{resource[name].upper()}"'})
        assert client.handle("GET", path + "?" + query, {}) == (
            200,
            dict(
                schemas=[MESSAGE + "ListResponse"],
                Resources=[first],
                totalResults=1,
                startIndex=1,
                itemsPerPage=1,
            ),
        )
        rows = client.handle("GET", path, {})[1]["Resources"]
        assert len(rows) == 2
        assert (
            client.handle("GET", path + "?startIndex=2&count=1", {})[1]["Resources"]
            == rows[1:]
        )
        empty = client.handle("GET", path + "?count=0", {})[1]
        assert empty["totalResults"] == 2 and empty["Resources"] == []
        for query in (
            "count=1&count=2",
            "count=1&count=",
            "filter=",
            "count=",
            "startIndex=",
            "unknown=",
            "startIndex=abc",
            "filter=bad",
            "sortBy=id",
            "filter=%XX",
        ):
            assert client.handle("GET", path + "?" + query, {})[0] == 400


def test_stale_write_returns_conflict(
    setup: Setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory, client, other = setup
    _, user = client.handle("POST", USERS, USER)
    stale = directory.snapshot()
    assert other.handle("POST", GROUPS, GROUP)[0] == 201
    with monkeypatch.context() as context:
        context.setattr(directory, "snapshot", lambda: stale)
        status, error = client.handle("PATCH", USERS + "/" + user["id"], patch(ACTIVE))
    assert status == 409 and error["status"] == "409"
    assert client.handle("GET", USERS + "/" + user["id"], {}) == (200, user)
