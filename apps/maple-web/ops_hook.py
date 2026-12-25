"""Operator-triggered incident forwarding from one trusted tenant ledger.

Use a 0600 UTF-8 JSON file (4096 bytes max) in a private 0700 directory.
Exactly three strings: tenant (operator slug), url (trusted HTTPS DNS name on
443 and a slash path of letters, digits, underscores and hyphens), key (dedicated
random 32 bytes as lowercase hex). No query, userinfo, redirects or proxy.

Receiver verifies X-Maple-Signature (sha256= plus lowercase HMAC-SHA256 hex
over the POST body), checks the tenant and recomputes Idempotency-Key (SHA256
hex of tenant:id:state). Deduplicate durably before returning 2xx and ignore
late regressions. Retry manually after unknown outcomes, never automatically.
"""

import hashlib
import hmac
import json
import re
from contextlib import closing
from http.client import HTTPException, HTTPSConnection
from pathlib import Path
from threading import Timer
from urllib.parse import urlsplit

from enterprise import _slug
from gateway import _parse
from maple.observe.__main__ import _private_bytes
from ops_incidents import _QUEUES
from ops_sender import _expire


def _target(config: Path, tenant: str) -> tuple[str, str, bytes]:
    try:
        data = _parse(_private_bytes(config, 4096))
        if (
            data.keys() != {"tenant", "url", "key"}
            or data["tenant"] != _slug(tenant)
            or not re.fullmatch("[0-9a-f]{64}", data["key"])
            or not re.fullmatch(
                r"https://[A-Za-z0-9.-]+/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]*",
                data["url"],
            )
        ):
            raise ValueError
        endpoint = urlsplit(data["url"])
        host = endpoint.netloc
        if len(host) > 253 or not re.fullmatch(
            r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}", host
        ):
            raise ValueError
        return host, endpoint.path, bytes.fromhex(data["key"])
    except (OSError, TypeError, ValueError, RecursionError):
        raise ValueError("invalid private hook configuration or tenant") from None


def forward(
    config: Path, tenant: str, incident: dict, *, deliver: bool = False
) -> dict:
    """Preview or send one Incidents.list() row. Raise ValueError on failure."""
    if (
        type(deliver) is not bool
        or type(incident) is not dict
        or type(tenant) is not str
    ):
        raise ValueError("invalid incident forwarding arguments")
    host, path, key = _target(config, tenant)
    payload = {
        field: incident.get(field, "") for field in ("id", "state", "queue", "code")
    }
    if (
        incident.get("tenant", tenant) != tenant
        or any(type(value) is not str for value in payload.values())
        or not re.fullmatch("[a-f0-9]{32}", payload["id"])
        or payload["state"] not in ("open", "acknowledged", "resolved")
        or _QUEUES.get(payload["code"]) != payload["queue"]
    ):
        raise ValueError("invalid incident metadata")
    payload["tenant"] = tenant
    identity = f"{tenant}:{payload['id']}:{payload['state']}".encode()
    digest = hashlib.sha256(identity).hexdigest()
    if deliver:
        body = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        headers = {
            "Content-Type": "application/json",
            "Idempotency-Key": digest,
            "X-Maple-Signature": "sha256=" + hmac.digest(key, body, "sha256").hex(),
        }
        try:
            with closing(HTTPSConnection(host, timeout=5)) as conn:
                conn.request("POST", path, body, headers)
                deadline = Timer(5, _expire, args=(conn.sock,))
                deadline.start()
                try:
                    with closing(conn.getresponse()) as response:
                        if not 200 <= response.status < 300:
                            raise ValueError
                finally:
                    deadline.cancel()
        except (OSError, HTTPException, ValueError):
            raise ValueError("incident delivery unconfirmed") from None
    return dict(delivered=deliver, idempotency_key=digest, incident=payload)
