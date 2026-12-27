"""Local SCIM 2.0 subset. The caller authenticates and bounds decoded requests."""

from __future__ import annotations

import json
import re
from typing import TYPE_CHECKING, Any
from urllib.parse import parse_qsl, unquote

if TYPE_CHECKING:
    from tools._studio_directory import Directory

_CORE = "urn:ietf:params:scim:schemas:core:2.0:"
_MESSAGE = "urn:ietf:params:scim:api:messages:2.0:"
_PAGE = 100
_ROUTE = re.compile(r"/scim/v2/(User|Group)s(?:/([A-Za-z0-9_-]+))?")
_DISCOVERY = re.compile(
    r"/scim/v2/(ServiceProviderConfig|ResourceTypes|Schemas)(?:/([^/]+))?"
)
_REMOVE = re.compile(r'members\[value eq "([A-Za-z0-9_-]+)"\]', re.I | re.ASCII)
_Object = dict[str, Any]
_Result = tuple[int, _Object]


def _error(status: int, detail: str, reason: str = "") -> _Result:
    result = dict(schemas=[_MESSAGE + "Error"], status=str(status), detail=detail)
    if reason:
        result["scimType"] = reason
    return status, result


def _page(query: str, resources: list[_Object], name: str | None = None) -> _Result:
    pairs = (
        parse_qsl(
            query,
            keep_blank_values=True,
            strict_parsing=True,
            errors="strict",
            max_num_fields=3,
        )
        if query
        else []
    )
    params = dict(pairs)
    if len(params) != len(pairs) or params.keys() - {"filter", "startIndex", "count"}:
        raise ValueError
    for key in ("startIndex", "count"):
        if key in params and not re.fullmatch(r"-?[0-9]{1,10}", params[key]):
            raise ValueError
    start = max(1, int(params.get("startIndex", "1")))
    count = max(0, min(_PAGE, int(params.get("count", _PAGE))))
    if "filter" in params:
        if name is None:
            return _error(400, "Discovery does not support filters.", "invalidFilter")
        match = re.fullmatch(name + r' +eq +(".*")', params["filter"], re.I | re.ASCII)
        if not match:
            return _error(400, "Expected an equality filter.", "invalidFilter")
        value = json.loads(match[1]).casefold()
        resources = [r for r in resources if r[name].casefold() == value]
    page = resources[start - 1 : start - 1 + count]
    return 200, dict(
        schemas=[_MESSAGE + "ListResponse"],
        totalResults=len(resources),
        startIndex=start,
        itemsPerPage=len(page),
        Resources=page,
    )


def _schema(kind: str) -> _Object:
    label = "userName" if kind == "User" else "displayName"
    attributes: list[_Object] = [
        dict(
            name=label,
            type="string",
            multiValued=False,
            required=True,
            caseExact=False,
            mutability="immutable",
            uniqueness="server",
        )
    ]
    if kind == "User":
        attributes.append(
            dict(
                name="active",
                type="boolean",
                multiValued=False,
                required=False,
                mutability="readWrite",
            )
        )
    else:
        attributes.append(
            dict(
                name="members",
                type="complex",
                multiValued=True,
                required=False,
                mutability="readWrite",
                subAttributes=[
                    dict(
                        name="value",
                        type="string",
                        multiValued=False,
                        required=True,
                        caseExact=True,
                        mutability="immutable",
                        description="ID of a User in this organization.",
                    )
                ],
            )
        )
    return dict(
        schemas=[_CORE + "Schema"],
        id=_CORE + kind,
        name=kind,
        attributes=attributes,
        meta=dict(resourceType="Schema"),
    )


def _discover(kind: str, identifier: str | None, query: str) -> _Result:
    if kind == "ServiceProviderConfig":
        if identifier:
            return _error(404, "Resource not found.")
        if query:
            raise ValueError
        return 200, dict(
            schemas=[_CORE + kind],
            meta=dict(resourceType=kind),
            patch=dict(supported=True),
            bulk=dict(supported=False, maxOperations=0, maxPayloadSize=0),
            filter=dict(supported=True, maxResults=_PAGE),
            changePassword=dict(supported=False),
            sort=dict(supported=False),
            etag=dict(supported=False),
            authenticationSchemes=[
                dict(
                    type="oauthbearertoken",
                    name="Bearer",
                    description="Use the organization-scoped Studio bearer over TLS.",
                    primary=True,
                )
            ],
        )
    resources = [
        (
            _schema(name)
            if kind == "Schemas"
            else dict(
                schemas=[_CORE + "ResourceType"],
                id=name,
                name=name,
                endpoint=f"/{name}s",
                schema=_CORE + name,
                meta=dict(resourceType="ResourceType"),
                description=f"Equality filter on {label}. PATCH supports {field} only.",
            )
        )
        for name, label, field in (
            ("User", "userName", "active"),
            ("Group", "displayName", "members"),
        )
    ]
    if identifier is None:
        return _page(query, resources)
    requested = unquote(identifier, errors="strict")
    for item in resources:
        if item["id"] == requested:
            return 200, item
    return _error(404, "Resource not found.")


def _members(items: object, users: set[str]) -> list[str]:
    if not isinstance(items, list) or len(items) > 1000:
        raise ValueError
    result = []
    for item in items:
        if not isinstance(item, dict) or item.keys() != {"value"}:
            raise ValueError
        value = item["value"]
        if not isinstance(value, str) or value not in users:
            raise ValueError
        result.append(value)
    if len(set(result)) != len(result):
        raise ValueError
    return result


def _patch(body: _Object, resource: _Object, users: set[str]) -> None:
    """Stage every operation on a private projection before a single versioned write."""
    operations = body.get("Operations")
    if (
        body.keys() != {"schemas", "Operations"}
        or body["schemas"] != [_MESSAGE + "PatchOp"]
        or not isinstance(operations, list)
        or not 1 <= len(operations) <= 100
    ):
        raise ValueError
    # Collapsing a suspension followed by reactivation into one active=True
    # write would leave previously issued sessions usable.
    if "active" in resource and len(operations) != 1:
        raise ValueError
    for operation in operations:
        if not isinstance(operation, dict) or operation.keys() - {
            "op",
            "path",
            "value",
        }:
            raise ValueError
        verb, path = operation.get("op"), operation.get("path")
        if not isinstance(verb, str) or not isinstance(path, str):
            raise ValueError
        verb = verb.lower()
        if verb not in ("add", "replace", "remove"):
            raise ValueError
        value = operation.get("value")
        if "active" in resource:
            if path != "active" or verb == "remove" or not isinstance(value, bool):
                raise ValueError
            resource["active"] = value
            continue
        current = {item["value"]: item for item in resource["members"]}
        if verb == "remove" and "value" not in operation:
            if path == "members":
                current.clear()
            elif (match := _REMOVE.fullmatch(path)) and match[1] in current:
                del current[match[1]]
            else:
                raise ValueError
        elif path == "members":
            ids = _members(value, users)
            if verb == "replace":
                current.clear()
            for member in ids:
                if verb == "remove":
                    current.pop(member, None)
                else:
                    current[member] = {"value": member}
        else:
            raise ValueError
        resource["members"] = list(current.values())


class Scim:
    """Provision one configured organization. Group membership never grants access."""

    def __init__(self, directory: Directory, org: str) -> None:
        self._directory = directory
        self._org = org

    def handle(self, method: str, path: str, body: _Object) -> _Result:
        """Return status and SCIM object. Emit no HTTP entity for 204."""
        from tools._studio_directory import Conflict, DirectoryUnavailable

        route, _, query = path.partition("?")
        match = _ROUTE.fullmatch(route) or _DISCOVERY.fullmatch(route)
        if not match:
            return _error(404, "Resource not found.")
        kind, identifier = match.groups()
        try:
            if (
                not isinstance(body, dict)
                or (method in ("GET", "DELETE") and body)
                or (query and (method != "GET" or identifier))
                or len(query) > 4096
                or re.search(r"%(?![0-9a-fA-F]{2})", query)
            ):
                raise ValueError
            return self._dispatch(method, kind, identifier, query, body)
        except DirectoryUnavailable:
            return _error(503, "Directory unavailable.")
        except Conflict:
            return _error(409, "Duplicate resource or concurrent change. Read again.")
        except ValueError:
            return _error(400, "Invalid request for this SCIM subset.", "invalidValue")

    def _dispatch(
        self, method: str, kind: str, identifier: str | None, query: str, body: _Object
    ) -> _Result:
        state = self._directory.snapshot()
        if not any(org["id"] == self._org for org in state["organizations"]):
            return _error(404, "Resource not found.")
        if kind not in ("User", "Group"):
            if method != "GET":
                return _error(405, "Discovery is read-only.")
            return _discover(kind, identifier, query)
        resources, users = self._resources(state, kind)
        is_user = kind == "User"
        name, field = ("userName", "active") if is_user else ("displayName", "members")
        if identifier and identifier not in resources:
            return _error(404, "Resource not found.")
        if method == "GET":
            if identifier:
                return 200, resources[identifier]
            return _page(query, list(resources.values()), name)
        version = state["version"]
        if method == "DELETE" and identifier:
            self._directory.change("scim", version, dict(op="retire", id=identifier))
            return 204, {}
        if method == "POST" and not identifier:
            if (
                body.get("schemas") != [_CORE + kind]
                or body.keys() - {"schemas", name, field}
                or not isinstance(body.get(name), str)
            ):
                raise ValueError
            resource = {**body, field: body.get(field, True if is_user else [])}
            command = {
                "op": "user" if is_user else "team",
                "org": self._org,
                "username" if is_user else "name": body[name],
            }
        elif method == "PATCH" and identifier:
            resource = resources[identifier]
            _patch(body, resource, users)
            command = dict(op=field, id=identifier)
        else:
            return _error(405, "Unsupported method for this resource.")
        if is_user and not isinstance(resource[field], bool):
            raise ValueError
        command[field] = (
            resource[field] if is_user else _members(resource[field], users)
        )
        resource["id"] = self._directory.change("scim", version, command)
        return (201 if method == "POST" else 200), resource

    def _resources(
        self, state: _Object, kind: str
    ) -> tuple[dict[str, _Object], set[str]]:
        """Whitelist attributes and membership references before addressing any ID."""
        users = {
            row["id"]: row
            for row in state["users"]
            if row["org"] == self._org and not row["retired"]
        }
        schema = [_CORE + kind]
        is_user = kind == "User"
        resources: dict[str, _Object] = {}
        if is_user:
            for uid, row in users.items():
                resources[uid] = dict(
                    schemas=schema,
                    id=uid,
                    userName=row["username"],
                    active=row["active"],
                )
        else:
            for team in state["teams"]:
                if team["org"] == self._org and not team["retired"]:
                    resources[team["id"]] = dict(
                        schemas=schema,
                        id=team["id"],
                        displayName=team["name"],
                        members=[
                            {"value": uid} for uid in team["members"] if uid in users
                        ],
                    )
        return resources, set(users)
