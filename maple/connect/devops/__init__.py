# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Fixed HTTPS metadata readers. Use through the host-owned Connect gateway."""

import base64
import json
from http.client import HTTPSConnection
from typing import Dict, List, Mapping, Optional, Tuple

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
        for group, profiles in _GROUPS.items()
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
    if (
        type(provider) is not str
        or provider not in _PROFILES
        or not isinstance(resources, Mapping)
        or not 1 <= len(resources) <= 256
    ):
        raise ConnectError("invalid")
    profile = _PROFILES[provider]
    authority = _authority(profile, host)
    if credential is not None and (
        profile.auth == "none"
        or not _matches(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", credential)
    ):
        raise ConnectError("invalid")
    targets: Dict[str, Tuple[Parts, str]] = {}
    for alias, parts in resources.items():
        if (
            not _matches(_COMPONENT, alias)
            or type(parts) is not tuple
            or len(parts) != len(profile.params)
            or not all(_matches(_COMPONENT, p) for p in parts)
        ):
            raise ConnectError("invalid")
        # Only URI-unreserved segments can enter the trusted template.
        targets[alias] = (parts, profile.path.format(*parts))

    def lookup(args: Dict[str, str], secret: Optional[str]) -> Data:
        target = targets.get(args["resource"])
        if target is None:
            raise ConnectError("denied")
        parts, path = target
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
        credential=None if profile.auth == "none" else credential or provider,
    )
