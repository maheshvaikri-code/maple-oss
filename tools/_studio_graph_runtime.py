"""Fixed Studio binding for registered graphs. No worker or approval port."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any, Iterable

from maple.durable import Database, DurableError
from tools._studio_data import StudioData

if TYPE_CHECKING:
    from maple.durable.graph_runtime import Deployment
    from tools._production_manifest import Bundle

__all__ = ["attach", "attach_production", "ReleaseDesk"]

_Row = dict[str, Any]
_NODE_FIELDS = {"fork", "join", "next", "select", "routes", "writes"}
_ERRORS = {
    "INVALID_INPUT": "Match the registered input names and types.",
    "INVALID_REQUEST": "Check the run ID.",
    "RUN_CONFLICT": "This run ID already belongs to another submission.",
    "RUN_NOT_FOUND": "No matching run was found.",
    "PLAN_MISMATCH": "The registered version does not match the database.",
    "POLICY_REVOKED": "This version is retired.",
    "RELEASE_INACTIVE": "This release is inactive. Check Settings → Environments.",
}


def _catalog(item: Deployment) -> _Row:
    document = item.document
    graph = document["graph"]
    nodes = {
        name: {k: v for k, v in node.items() if k in _NODE_FIELDS}
        for name, node in graph["nodes"].items()
    }
    return dict(
        capability=item.capability,
        implementation=item.implementation,
        inputs={name: graph["state"][name] for name in graph["inputs"]},
        effects=document["effects"],
        graph=dict(name=graph["name"], entry=graph["entry"], nodes=nodes),
        positions=document["positions"],
    )


def _status(item: Deployment, data: _Row, run_id: str) -> _Row:
    graph = item.document["graph"]
    checkpoint = data["checkpoint"] or {}
    next_node = checkpoint.get("next_node", graph["entry"])
    if not data["active"] or data["state"] not in (
        "ready",
        "leased",
        "awaiting_approval",
    ):
        next_node = None
    return dict(
        runId=run_id,
        capability=item.capability,
        state=data["state"],
        generation=data["generation"],
        active=data["active"],
        next=next_node if next_node in graph["nodes"] else None,
        completed=[
            name
            for name in checkpoint.get("completed_nodes", [])
            if name in graph["nodes"]
        ],
        events=[
            {k: event[k] for k in ("seq", "event", "generation", "recorded")}
            for event in data["events"]
        ],
    )


def _check_login(
    db: Database, workspace: str, role: str, capabilities: list[str]
) -> None:
    # Reject inherited ownership and incompatible privileges on every request.
    with db._transaction() as cur:
        cur.execute(
            """
            SELECT pg_catalog.pg_has_role(session_user, nspowner, 'MEMBER'),
                   maple_v1.allowed(%s,'submitter'),
                   maple_v1.allowed(%s,'approver'),
                   maple_v1.allowed(%s,'operator'),
                   NOT EXISTS (
                       SELECT FROM pg_catalog.unnest(%s::text[]) AS c(cap)
                        WHERE maple_v1.allowed(%s,'worker',c.cap)
                           OR maple_v1.allowed(%s,'graph_observer',c.cap) <> %s
                   )
              FROM pg_catalog.pg_namespace WHERE nspname='maple_v1'
            """,
            (
                workspace,
                workspace,
                workspace,
                capabilities,
                workspace,
                workspace,
                role == "reviewer",
            ),
        )
        rights = cur.fetchone()
    if not rights or tuple(rights) != (False, role == "author", False, False, True):
        raise PermissionError


def attach(source: StudioData, db: Database, deployments: Iterable[Deployment]) -> None:
    """Bind once before serving. Use a dedicated runtime submitter or reviewer."""
    _bind(source, db, deployments, production=False)


def attach_production(source: StudioData, db: Database, bundle: Bundle) -> None:
    """Bind a trusted manifest to one managed Studio listener before serving."""
    if (source._tenant, source._workspace) != (bundle.tenant, bundle.workspace):
        raise ValueError("Production manifest does not match this Studio project")
    _bind(source, db, bundle.deployments, production=True)


def _readiness(db: Database, item: Deployment, *, health: bool = False) -> _Row:
    from tools._production_gate import control
    from tools._production_health import report

    status = control(db, item, health=True) if health else control(db, item)
    fields = (
        "capability",
        "fingerprint",
        "revision",
        "active",
        "pending",
        "workers",
        "ready",
    )
    return {
        **{key: status[key] for key in fields},
        **(report(status) if health else {}),
        "recent": [
            {key: entry[key] for key in ("action", "at", "revision")}
            for entry in status["recent"]
        ],
    }


def _bind(
    source: StudioData,
    db: Database,
    deployments: Iterable[Deployment],
    *,
    production: bool,
) -> None:
    from maple.durable.graph_runtime import Deployment

    if not isinstance(source, StudioData) or "graph_runtime" in vars(source):
        raise ValueError("Expected an unbound Studio source")
    workspace, tenant, role = source._workspace, source._tenant, source.role
    runtime = source._runtime
    if (
        role not in ("author", "reviewer")
        or (db.database, db.host, db.port, db.unix_sock)
        != (runtime.database, runtime.host, runtime.port, runtime.unix_sock)
        or db.user in (runtime.user, source._operator.user, source._reporting.user)
    ):
        raise ValueError("Expected a dedicated login for this runtime")
    catalog: dict[str, Deployment] = {}
    for item in deployments:
        if (
            type(item) is not Deployment
            or item.workspace != workspace
            or item.capability in catalog
        ):
            raise ValueError("Expected unique registered versions for this workspace")
        catalog[item.capability] = item
    if not catalog:
        raise ValueError("Expected a registered version")
    _check_login(db, workspace, role, list(catalog))
    if production:
        for item in catalog.values():
            _readiness(db, item)

    def request(host: StudioData, access: str, body: _Row) -> _Row:
        if host is not source or (host._workspace, host._tenant, host.role) != (
            workspace,
            tenant,
            role,
        ):
            raise PermissionError
        can_submit = role == access == "author"
        op = body.get("op")
        if op == "submit" and not can_submit:
            raise PermissionError
        try:
            source._changes().current()
            _check_login(db, workspace, role, list(catalog))
            if production and body == {"op": "readiness"}:
                return dict(
                    deployments=[
                        _readiness(db, d, health=role == "reviewer")
                        for d in catalog.values()
                    ]
                )
            if body == {"op": "catalog"}:
                return dict(
                    deployments=[_catalog(d) for d in catalog.values()],
                    canSubmit=can_submit,
                )
            fields = {"op", "capability", "runId"}
            if op == "submit":
                fields.add("inputs")
            if op not in ("submit", "status") or body.keys() != fields:
                return {"error": "Check the graph operation and fields."}
            capability = body["capability"]
            if not isinstance(capability, str) or capability not in catalog:
                return {"error": "Choose a registered version."}
            deployment = catalog[capability]
            run_id = body["runId"]
            if not isinstance(run_id, str) or not re.fullmatch(
                r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", run_id
            ):
                return {"error": _ERRORS["INVALID_REQUEST"]}
            if op == "submit":
                if production:
                    # Check enrollment here. Atomic admission and duplicate
                    # handling belong to PostgreSQL, even for a paused release.
                    _readiness(db, deployment)
                deployment.plan.submit(db, run_id, body["inputs"])
            if role == "reviewer":
                data = db.call(
                    "graph_progress",
                    workspace,
                    capability,
                    deployment.plan.fingerprint,
                    run_id,
                )
            else:
                data = deployment.plan.status(db, run_id)
            return _status(deployment, data, run_id)
        except DurableError as exc:
            if exc.code == "FORBIDDEN":
                raise PermissionError from exc
            return {
                "error": _ERRORS.get(
                    exc.code, "Check status with the same run ID before retrying."
                )
            }

    setattr(source, "graph_runtime", request)
    if production:
        setattr(source, "production_runtime", True)


class ReleaseDesk:
    """Single-project listener with only a dedicated release login."""

    def __init__(self, db: Database, bundle: Bundle, role: str) -> None:
        if (
            role not in ("operator", "approver")
            or not bundle.deployments
            or any(item.workspace != bundle.workspace for item in bundle.deployments)
        ):
            raise ValueError("Invalid release scope")
        self._tenant, self._workspace = bundle.tenant, bundle.workspace
        self._operator, self.role, self._bundle = db, role, bundle
        self._check()
        for item in bundle.deployments:
            _readiness(db, item, health=True)

    def _check(self) -> None:
        try:
            with self._operator._transaction() as cur:
                self._require_login(cur)
        except DurableError as exc:
            if exc.code == "FORBIDDEN":
                raise PermissionError from exc
            raise

    def _require_login(self, cur: Any) -> None:
        cur.execute("SET LOCAL search_path=pg_catalog")
        cur.execute(
            """
                SELECT session_user=current_user AND session_user=%s
                  AND NOT (rolsuper OR rolcreaterole OR rolcreatedb OR rolreplication
                           OR rolbypassrls)
                  AND NOT EXISTS (SELECT FROM pg_auth_members WHERE member=r.oid)
                  AND NOT has_database_privilege(current_database(),'CREATE')
                  AND NOT has_schema_privilege('maple_v1','CREATE')
                  AND NOT EXISTS (
                      SELECT FROM pg_class WHERE relnamespace='maple_v1'::regnamespace
                        AND relkind IN ('r','p','v','m','f')
                        AND (has_table_privilege(oid,'TRUNCATE,TRIGGER')
                             OR has_any_column_privilege(
                                 oid,'SELECT,INSERT,UPDATE,REFERENCES')
                             OR has_table_privilege(oid,'DELETE')))
                  AND maple_v1.production_login(%s,%s)
                  FROM pg_roles r WHERE rolname=session_user
            """,
            (self._operator.user, self._workspace, self.role),
        )
        if not cur.fetchone()[0]:
            raise DurableError("FORBIDDEN")

    def snapshot(self) -> _Row:
        self._check()
        return dict(
            tenant=self._tenant,
            workspace=self._workspace,
            role=self.role,
            releaseOnly=True,
        )

    def request(self, access: str, body: _Row) -> _Row:
        if access != self.role:
            raise PermissionError
        if body == {"op": "readiness"}:
            self._check()
            return dict(
                deployments=[
                    _readiness(self._operator, item, health=True)
                    for item in self._bundle.deployments
                ]
            )
        op = body.get("op")
        if op not in (
            ("propose", "pause") if access == "operator" else ("approve", "reject")
        ):
            raise PermissionError
        if (
            body.keys() != {"op", "capability", "fingerprint", "revision", "confirm"}
            or body["confirm"] is not True
            or type(body["revision"]) is not int
            or not 0 <= body["revision"] < 2**53
        ):
            raise ValueError("Confirm the release and revision")
        item = next(
            (d for d in self._bundle.deployments if d.capability == body["capability"]),
            None,
        )
        if item is None or body["fingerprint"] != item.plan.fingerprint:
            raise PermissionError
        # Recheck on a fresh READ COMMITTED snapshot after any lock wait.
        # A change in grants while the decision was blocked rolls it back.
        with self._operator._transaction() as cur:
            cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
            self._require_login(cur)
            cur.execute(
                "SELECT maple_v1.production_control(%s,%s,%s,%s,%s)",
                (
                    self._workspace,
                    item.capability,
                    item.plan.fingerprint,
                    op,
                    str(body["revision"]),
                ),
            )
            result = cur.fetchone()[0]
            self._require_login(cur)
        return dict(action=op, revision=result["revision"])
