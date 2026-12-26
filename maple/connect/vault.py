# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Host-configured, uncached Vault KV v2 credential lookup."""

import inspect
from typing import Callable, Dict, Mapping, Tuple

from .contract import ConnectError
from .credentials import _MAX_BINDINGS, _secret
from .devops import _COMPONENT, _LABEL, _read
from .gateway import _principal
from .messaging import _matches

__all__ = ["VaultResolver"]

_Key = Tuple[str, str]
_Target = Tuple[str, str, str]


def _validate_host(host: str) -> None:
    if type(host) is not str or len(host) > 259:
        raise ConnectError("invalid")
    dns, sep, port = host.partition(":")
    if (
        len(dns) > 253
        or not all(_matches(_LABEL, label) for label in dns.split("."))
        or (sep and (not _matches(r"[1-9][0-9]{0,4}", port) or int(port) > 65535))
    ):
        raise ConnectError("invalid")


class VaultResolver:
    """Resolve Connect (tenant, alias) pairs at a trusted DNS host[:port].

    Bind up to 1024 pairs to (mount, slash-separated path, field) tuples.
    Each component starts with an ASCII alphanumeric and may contain up to
    127 more alphanumerics, dots, underscores or hyphens. Paths cap at 1024
    characters. Supply a synchronous, deadline-bound token(tenant) callback.

    Invalid configuration or identifiers raise ConnectError('invalid').
    Each bound lookup gets a fresh token and makes one HTTPS GET (10 second
    socket timeout, 1 MiB JSON limit). Missing bindings and lookup failures
    raise ConnectError('failed'). No redirects, retries or cached secrets.
    """

    def __init__(
        self, host: str, bindings: Mapping[_Key, _Target], token: Callable[[str], str]
    ) -> None:
        _validate_host(host)
        if (
            not callable(token)
            or inspect.iscoroutinefunction(token)
            or not isinstance(bindings, Mapping)
            or len(bindings) > _MAX_BINDINGS
        ):
            raise ConnectError("invalid")
        self._host = host
        self._token = token
        self._bindings: Dict[_Key, Tuple[str, str]] = {}
        for pair, target in bindings.items():
            if type(pair) is not tuple or len(pair) != 2:
                raise ConnectError("invalid")
            _principal(*pair)
            if type(target) is not tuple or len(target) != 3:
                raise ConnectError("invalid")
            mount, path, field = target
            if (
                type(path) is not str
                or len(path) > 1024
                or not all(
                    _matches(_COMPONENT, part)
                    for part in (mount, field, *path.split("/"))
                )
            ):
                raise ConnectError("invalid")
            self._bindings[pair] = (f"/v1/{mount}/data/{path}", field)

    def __call__(self, tenant: str, alias: str) -> str:
        """Return only the selected printable field from a live secret version."""
        _principal(tenant, alias)
        try:
            path, field = self._bindings[tenant, alias]
            token = self._token(tenant)
            if inspect.iscoroutine(token):
                token.close()
            if not _matches(r"[!-~]{1,16384}", token):
                raise ConnectError("failed")
            headers = {"Accept": "application/json", "X-Vault-Token": token}
            data = _read(self._host, path, headers)["data"]
            metadata = data["metadata"]
            if (
                metadata["destroyed"] is not False
                or metadata["deletion_time"] != ""
                or type(metadata["version"]) is not int
                or metadata["version"] <= 0
            ):
                raise ConnectError("failed")
            value: str = data["data"][field]
            _secret(value)
            return value
        except Exception:
            # Raise outside the handler to discard sensitive exception context.
            pass
        raise ConnectError("failed")
