# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Fixed HTTPS metadata readers. Use through the host-owned Connect gateway."""

import base64
import json
from http.client import HTTPSConnection
from typing import Dict, List, Mapping, Optional

from ... import __version__
from ..contract import ConnectError, Operation
from ..messaging import _invalid_constant, _matches, _unique
from . import delivery, platform, source
from .profile import Data, Parts, Profile, require

__all__ = ["developer", "developer_inventory"]

_GROUPS = {
    "source": source.PROFILES,
    "delivery": delivery.PROFILES,
    "platform": platform.PROFILES,
}
_PROFILES = {
    key: value for profiles in _GROUPS.values() for key, value in profiles.items()
}
_COMPONENT = r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}"
_LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
_MAX_REPLY = 1024 * 1024


def developer_inventory(query: str = "") -> List[Data]:
    """Search supported profiles offline. This function never grants access."""
    return _inventory(_GROUPS, query)


def _inventory(groups: Mapping[str, Dict[str, Profile]], query: str) -> List[Data]:
    if type(query) is not str or len(query) > 128:
        raise ConnectError("invalid")
    return [
        {
            "operation": key + ".read",
            "title": profile.title,
            "category": group,
            "host": profile.host or None,
            "parameters": list(profile.params),
            "auth": profile.auth,
            "approval": True,
        }
        for group, profiles in groups.items()
        for key, profile in sorted(profiles.items())
        if query.casefold() in f"{key}.read {profile.title} {group}".casefold()
    ]


def _authority(profile: Profile, host: Optional[str]) -> str:
    if profile.host:
        if host is not None:
            raise ConnectError("invalid")
        return profile.host
    if type(host) is not str or len(host) > 259:
        raise ConnectError("invalid")
    dns, sep, port = host.partition(":")
    if (
        len(dns) > 253
        or not all(_matches(_LABEL, label) for label in dns.split("."))
        or (sep and (not _matches(r"[1-9][0-9]{0,4}", port) or int(port) > 65535))
    ):
        raise ConnectError("invalid")
    return host


def _headers(profile: Profile, secret: Optional[str]) -> Dict[str, str]:
    headers = {
        "User-Agent": f"MAPLE-Connect/{__version__} (+https://mapleagent.org)",
        "Accept": "application/json",
        **dict(profile.headers),
    }
    scheme = profile.auth
    if scheme == "none":
        return headers
    if secret is None or not _matches(r"[!-~]{1,4096}", secret):
        raise ConnectError("failed")
    if scheme == "basic":
        user, _, password = secret.partition(":")
        require(bool(user and password))
        headers["Authorization"] = "Basic " + base64.b64encode(secret.encode()).decode()
    elif scheme.startswith("header:"):
        header = scheme.partition(":")[2]
        require(_matches(r"[A-Za-z][A-Za-z0-9-]{0,63}", header))
        headers[header] = secret
    elif scheme in ("bearer", "token"):
        headers["Authorization"] = (
            "Bearer " if scheme == "bearer" else "token "
        ) + secret
    else:
        header = {
            "private-token": "PRIVATE-TOKEN",
            "circle-token": "Circle-Token",
            "x-redmine-api-key": "X-Redmine-API-Key",
        }[scheme]
        headers[header] = secret
    return headers


def _integer(raw: str) -> int:
    # Enforce a resource bound even on runtimes without an integer digit cap.
    require(len(raw) <= 20)
    return int(raw)


def _read(host: str, path: str, headers: Dict[str, str]) -> Data:
    connection = HTTPSConnection(host, timeout=10)
    try:
        connection.request("GET", path, headers=headers)
        response = connection.getresponse()
        mime = response.getheader("Content-Type", "").partition(";")[0].strip().lower()
        require(
            response.status == 200
            and (
                mime == "application/json"
                or (mime.startswith("application/") and mime.endswith("+json"))
            )
        )
        require(
            response.getheader("Content-Encoding", "identity").lower() == "identity"
        )
        length = response.getheader("Content-Length")
        if length is not None:
            require(_matches(r"[0-9]{1,8}", length) and int(length) <= _MAX_REPLY)
        raw = response.read(_MAX_REPLY + 1)
        require(len(raw) <= _MAX_REPLY and (length is None or len(raw) == int(length)))
    finally:
        connection.close()
    data = json.loads(
        raw.decode("utf-8"),
        object_pairs_hook=_unique,
        parse_constant=_invalid_constant,
        parse_int=_integer,
    )
    if (
        not isinstance(data, dict)
        or data.get("error") not in (None, "")
        or data.get("errors")
    ):
        raise ConnectError("failed")
    return data


def developer(
    provider: str,
    resources: Mapping[str, Parts],
    *,
    host: Optional[str] = None,
    credential: Optional[str] = None,
) -> Operation:
    """Bind exact local aliases to an approved, single-attempt metadata reader.

    Resource tuples follow developer_inventory(). Only operator-hosted profiles
    take a DNS authority. Public profiles reject credentials.
    """
    return _reader(_PROFILES, provider, resources, host, credential)


def _reader(
    profiles: Dict[str, Profile],
    provider: str,
    resources: Mapping[str, Parts],
    host: Optional[str],
    credential: Optional[str],
) -> Operation:
    if type(provider) is not str or provider not in profiles:
        raise ConnectError("invalid")
    profile = profiles[provider]
    authority = _authority(profile, host)
    alias = _credential(provider, credential, profile.auth == "none")
    targets = _targets(resources, len(profile.params))

    def lookup(args: Dict[str, str], secret: Optional[str]) -> Data:
        target = targets.get(args["resource"])
        if target is None:
            raise ConnectError("denied")
        parts = target
        path = profile.path.format(*parts)
        try:
            data = _read(authority, path, _headers(profile, secret))
            if provider == "jenkins":
                require(
                    data.get("url") == f"https://{authority}/job/{parts[0]}/{parts[1]}/"
                )
            return profile.project(data, parts)
        except Exception:
            # Discard private response and transport details, including chains.
            failure = ConnectError("failed")
        raise failure

    return Operation(
        provider + ".read",
        f"Read approved {profile.title} metadata.",
        ("resource",),
        lookup,
        credential=alias,
    )


def _credential(
    provider: str, credential: Optional[str], public: bool = False
) -> Optional[str]:
    if credential is not None and (
        public or not _matches(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", credential)
    ):
        raise ConnectError("invalid")
    return None if public else credential or provider


def _targets(resources: Mapping[str, Parts], arity: int) -> Dict[str, Parts]:
    if not isinstance(resources, Mapping) or not 1 <= len(resources) <= 256:
        raise ConnectError("invalid")
    targets = dict(resources)
    for alias, parts in targets.items():
        if (
            not _matches(_COMPONENT, alias)
            or type(parts) is not tuple
            or len(parts) != arity
            or not all(_matches(_COMPONENT, p) for p in parts)
        ):
            raise ConnectError("invalid")
    return targets
