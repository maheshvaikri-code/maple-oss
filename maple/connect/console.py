# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Tenant-specific WSGI application behind a trusted HTTPS session host."""

import hmac
import json
import re
import secrets
from typing import Any, Callable, Dict, List, Tuple
from uuid import uuid4

from .console_ui import console_html
from .contract import ConnectError
from .control_store import _unique
from .distributed import _VERSION, DistributedConnectorManager
from .federation import Federation
from .gateway import _NAME, _matches
from .journal import OperationsJournal
from .regions import RegionalRouter
from .vault import _validate_host

_Env = Dict[str, Any]
_Response = Tuple[str, Any]


class OperationsConsole:
    """Mount at a dedicated HTTPS origin behind authenticated middleware.

    The host supplies maple.token privately in the WSGI environment on every
    request. Never populate it from an unverified client identity header.
    """

    def __init__(
        self,
        manager: DistributedConnectorManager,
        router: RegionalRouter,
        journal: OperationsJournal,
        federation: Federation,
        *,
        origin: str,
    ):
        if (
            type(origin) is not str
            or not origin.startswith("https://")
            or manager._tenant != router._tenant
            or manager._store is not router._store
            or manager._store is not journal._store
        ):
            raise ConnectError("invalid")
        _validate_host(origin[8:])
        self._origin = origin
        self._manager = manager
        self._router = router
        self._journal = journal
        self._federation = federation
        self._key = secrets.token_bytes(32)

    def _snapshot(self, role: str, csrf: str) -> _Response:
        operations = self._manager.report()["operations"]
        if role != "operator":
            for item in operations:
                del item["version"]
        usage = None
        if role == "auditor":
            usage = self._journal.report(self._manager._tenant)
            for row in [usage, *usage["rows"]]:
                row["cost_micros"] = str(row["cost_micros"])
        return "200 OK", dict(
            role=role,
            csrf=csrf if role == "operator" else "",
            operations=operations,
            regions=self._router.report(),
            usage=usage,
        )

    def _change(self, env: _Env, actor: str, csrf: str) -> _Response:
        if env.get("HTTP_ORIGIN") != self._origin or not hmac.compare_digest(
            env.get("HTTP_X_MAPLE_CSRF", "").encode(), csrf.encode()
        ):
            return "403 Forbidden", {}
        if (
            env.get("CONTENT_TYPE") != "application/json"
            or env.get("HTTP_TRANSFER_ENCODING")
            or not re.fullmatch("[1-9][0-9]{0,3}", env.get("CONTENT_LENGTH", ""))
        ):
            return "400 Bad Request", {}
        size = int(env["CONTENT_LENGTH"])
        if size > 2048:
            return "413 Content Too Large", {}
        body = env["wsgi.input"].read(size)
        try:
            data = json.loads(body.decode("utf-8"), object_pairs_hook=_unique)
            if (
                len(body) != size
                or type(data) is not dict
                or set(data) != {"enabled", "operation", "expected"}
                or type(data["enabled"]) is not bool
                or not _matches(_NAME, data["operation"])
                or not _matches(_VERSION, data["expected"])
            ):
                return "400 Bad Request", {}
        except (ValueError, RecursionError):
            return "400 Bad Request", {}
        enabled = data["enabled"]
        name = data["operation"]
        audit = self._journal._admin_sink(enabled)
        tenant = self._manager._tenant
        request_id = str(uuid4())
        audit(tenant, actor, name, "start", request_id)
        try:
            self._manager.set_enabled(name, enabled, expected=data["expected"])
        except ConnectError as exc:
            if exc.code != "conflict":
                # A lost commit acknowledgment leaves an incomplete journal pair.
                raise
            audit(tenant, actor, name, "denied", request_id)
            return "409 Conflict", {}
        audit(tenant, actor, name, "success", request_id)
        return "200 OK", {}

    def _dispatch(self, env: _Env) -> _Response:
        if (
            env.get("wsgi.url_scheme") != "https"
            or env.get("HTTP_HOST") != self._origin[8:]
            or env.get("HTTP_SEC_FETCH_SITE", "none") not in ("none", "same-origin")
        ):
            return "403 Forbidden", {}
        token = env.get("maple.token", "")
        tenant = self._manager._tenant
        actor, role = self._federation.authenticate(token, tenant)
        csrf = hmac.digest(self._key, token.encode(), "sha256").hex()
        method, path = env["REQUEST_METHOD"], env["PATH_INFO"]
        query = env.get("QUERY_STRING", "")
        if method == "GET" and path == "/events" and role == "auditor":
            cursor = re.fullmatch(r"after=([0-9]{1,19})", query)
            if cursor is None or int(cursor[1]) >= 2**63:
                return "400 Bad Request", {}
            return "200 OK", dict(
                events=self._journal.events(tenant, after=int(cursor[1]))
            )
        if query:
            return "403 Forbidden", {}
        if method == "GET" and path == "/":
            return "200 OK", console_html()
        if method == "GET" and path == "/snapshot":
            return self._snapshot(role, csrf)
        if method == "POST" and path == "/change" and role == "operator":
            return self._change(env, actor, csrf)
        return "403 Forbidden", {}

    def __call__(
        self, environ: _Env, start_response: Callable[..., Any]
    ) -> List[bytes]:
        try:
            status, result = self._dispatch(environ)
            html = isinstance(result, str)
            body = (result if html else json.dumps(result, allow_nan=False)).encode()
        except Exception as exc:
            status = (
                "403 Forbidden"
                if isinstance(exc, ConnectError) and exc.code == "denied"
                else "503 Service Unavailable"
            )
            body = b"{}"
            html = False
        start_response(
            status,
            [
                (
                    "Content-Type",
                    "text/html; charset=utf-8" if html else "application/json",
                ),
                ("Content-Length", str(len(body))),
                ("Cache-Control", "no-store"),
                ("Content-Security-Policy", "frame-ancestors 'none'"),
                ("X-Content-Type-Options", "nosniff"),
                ("Referrer-Policy", "no-referrer"),
                ("Cross-Origin-Resource-Policy", "same-origin"),
            ],
        )
        return [body]
