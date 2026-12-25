"""Exchange one upstream credential for parameters to pass promptly to ops.issue.

Use separate 0600 files in a stable private directory. The credential is
1–8192 visible ASCII bytes including an optional final LF. Config is a UTF-8
JSON object up to 16 KiB containing exactly these nonempty strings:

* endpoint (HTTPS DNS host, optional port and absolute path, no query),
  bearer (separate provider authorization for RFC 7662 introspection)
* issuer, audience, subject (exact single-string iss, aud, sub matches)
* tenant, principal (operator slugs), role (viewer or responder)

Require active=true and integer exp in UTC epoch seconds. If present, iat
and nbf must be integer seconds in the past or present. Synchronize clocks.
One direct request with standard verified TLS, no redirects or retries.
"""

import re
import time
from contextlib import closing
from http.client import HTTPException, HTTPSConnection
from pathlib import Path
from threading import Timer
from urllib.parse import urlencode, urlsplit

from enterprise import _slug
from gateway import _parse
from maple.observe.__main__ import _private_bytes
from ops_sender import _expire

_FIELDS = {
    "endpoint",
    "bearer",
    "issuer",
    "audience",
    "subject",
    "tenant",
    "principal",
    "role",
}
_MAX_JSON = 16_384
_TIMEOUT_SECONDS = 5


def _introspect(endpoint: str, bearer: str, token: str) -> dict:
    if not re.fullmatch(
        r"https://[a-zA-Z0-9.-]+(?::[0-9]{1,5})?(?:/[a-zA-Z0-9._~/-]*)?", endpoint
    ):
        raise ValueError("invalid provider endpoint")
    url = urlsplit(endpoint)
    if not url.hostname or url.port == 0:
        raise ValueError("invalid provider address")
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Authorization": "Bearer " + bearer,
        "Accept": "application/json",
    }
    body = urlencode({"token": token}).encode("ascii")
    deadline = time.monotonic() + _TIMEOUT_SECONDS
    with closing(
        HTTPSConnection(url.hostname, url.port, timeout=_TIMEOUT_SECONDS)
    ) as conn:
        conn.request("POST", url.path or "/", body, headers)
        remaining = deadline - time.monotonic()
        if remaining <= 0 or conn.sock is None:
            raise TimeoutError()
        timer = Timer(remaining, _expire, args=(conn.sock,))
        timer.start()
        try:
            with closing(conn.getresponse()) as response:
                mime = response.getheader("Content-Type", "")
                if (
                    response.status != 200
                    or mime.partition(";")[0].strip().lower() != "application/json"
                ):
                    raise ValueError("invalid provider response")
                raw = response.read(_MAX_JSON + 1)
                if (
                    len(raw) > _MAX_JSON
                    or response.length
                    or time.monotonic() >= deadline
                ):
                    raise ValueError("invalid response size or timeout")
        finally:
            timer.cancel()
    return _parse(raw)


def exchange(config: Path, credential: Path) -> tuple[str, str, str, int]:
    """Return tenant, principal, role and whole seconds left, or raise ValueError."""
    try:
        mapping = _parse(_private_bytes(config, _MAX_JSON))
        if mapping.keys() != _FIELDS or any(
            not isinstance(v, str) or not v or not v.isprintable() or v.strip() != v
            for v in mapping.values()
        ):
            raise ValueError("invalid mapping")
        tenant, principal = _slug(mapping["tenant"]), _slug(mapping["principal"])
        role = mapping["role"]
        token = _private_bytes(credential, 8192).decode("ascii").removesuffix("\n")
        if (
            role not in ("viewer", "responder")
            or not re.fullmatch(r"[!-~]+", token)
            or not re.fullmatch(r"[a-zA-Z0-9._~+/-]+=*", mapping["bearer"])
        ):
            raise ValueError("invalid role or credential")
    except (ValueError, OSError, RecursionError):
        raise ValueError(
            "check private identity mapping and credential files"
        ) from None
    try:
        claims = _introspect(mapping["endpoint"], mapping["bearer"], token)
    except (ValueError, OSError, HTTPException, RecursionError, OverflowError):
        raise ValueError("identity introspection failed") from None

    now = time.time_ns()
    expiry = claims.get("exp")
    if (
        claims.get("active") is not True
        or "error" in claims
        or claims.get("iss") != mapping["issuer"]
        or claims.get("aud") != mapping["audience"]
        or claims.get("sub") != mapping["subject"]
        or type(expiry) is not int
        or any(
            type(t) is not int or not 0 <= t <= now // 1_000_000_000
            for t in (claims.get("nbf", 0), claims.get("iat", 0))
        )
    ):
        raise ValueError("identity denied")
    ttl = min(300, (expiry * 1_000_000_000 - now) // 1_000_000_000)
    if ttl < 1:
        raise ValueError("identity expired or expiring")
    return tenant, principal, role, ttl
