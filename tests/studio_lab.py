"""Disposable PostgreSQL fixture for the browser matrix. Never reads a site DSN."""

from __future__ import annotations

import argparse
import json
import secrets
import tempfile
from contextlib import ExitStack, closing
from dataclasses import replace
from pathlib import Path
from threading import Thread
from time import time
from typing import TYPE_CHECKING, Any, Callable

from maple.durable import Database, DurableClient, DurableWorker
from maple.observe import Event, Ledger, RateCard, usage
from maple.security._authority import PolicyAuthority
from maple.security._policy_changes import PolicyChanges
from maple.security.governance import Grant, Rule
from tools.durable_restore_drill import _command, _server

if TYPE_CHECKING:
    from tests._studio_submissions import Submissions
    from tools._studio_data import StudioData
    from tools._studio_graph_home import Home

TENANT = "northstar"
WORKSPACE = "procurement"


def _seed_review(db: Database, client: DurableClient, workspace: str) -> None:
    for workflow, name, approval in [
        ("purchase-release", "release", True),
        ("supplier-notice", "notify", False),
    ]:
        plan = [[dict(name=name, policy="opaque", approval=approval)]]
        db.define(workspace, workflow, "1", plan)
        client.submit(workflow, workflow, "1", {}, plan)

    def interrupted(*args: object) -> None:
        raise RuntimeError("Synthetic uncertain outcome")

    db.grant("runner", workspace, "worker", "supplier-notice@1")
    with DurableWorker(
        replace(db, user="runner"),
        workspace,
        "Elm",
        "supplier-notice",
        "1",
        {"notify": interrupted},
    ) as worker:
        if not worker.run_once():
            raise RuntimeError("Missing lab notice")


def prepare(
    owner: Database,
    stack: ExitStack,
    *,
    workflow_review: bool = False,
    incidents: bool = False,
    tenant: str = TENANT,
    workspace: str = WORKSPACE,
) -> Database:
    with closing(owner.connect()) as conn, closing(conn.cursor()) as cur:
        conn.autocommit = True
        cur.execute("CREATE DATABASE workflows")
        for login in ("author", "reviewer", "reporter", "observer", "sender", "runner"):
            cur.execute(f'CREATE ROLE "{login}" LOGIN')
    db = replace(owner, database="workflows")
    db.install()
    db.grant("sender", workspace, "submitter")
    client = DurableClient(replace(db, user="sender"), workspace)
    for i, (agent, workflow) in enumerate(
        [
            ("Atlas", "supplier-screening"),
            ("Cedar", "contract-review"),
            ("Birch", "invoice-matching"),
            ("Delta", "payment-checks"),
        ]
    ):
        plan = [
            [{"name": name, "policy": "pure"}]
            for name in ("collect", "verify", "reconcile")
        ]
        db.grant("runner", workspace, "worker", workflow + "@1")
        db.define(workspace, workflow, "1", plan)
        worker = stack.enter_context(
            DurableWorker(
                replace(db, user="runner"),
                workspace,
                agent,
                workflow,
                "1",
                {row[0]["name"]: lambda payload, prior, key: payload for row in plan},
            )
        )
        client.submit(agent, workflow, "1", {"private": "test-only-secret"}, plan)
        for _ in range(3 - i):
            if not worker.run_once():
                raise RuntimeError("Missing lab work")
    if workflow_review:
        with db._transaction() as cur:
            cur.execute("CREATE ROLE workflow_reviewer LOGIN")
        db.grant("workflow_reviewer", workspace, "approver")
    if workflow_review or incidents:
        _seed_review(db, client, workspace)
    with db._transaction() as cur:
        cur.execute(
            "GRANT SELECT(revision,kind,occurred_at,run_id) "
            "ON maple_v1.events TO observer"
        )
        cur.execute("GRANT USAGE ON SCHEMA maple_v1 TO observer")
        cur.execute(
            "GRANT SELECT(workspace,agent_id,capabilities,expires_at) "
            "ON maple_v1.agents TO observer"
        )
        cur.execute(
            "GRANT SELECT(workspace,run_id,workflow,version,state,created_at) "
            "ON maple_v1.runs TO observer"
        )
        cur.execute(
            "GRANT SELECT(run_id,name,stage,state,agent_id,generation) "
            "ON maple_v1.tasks TO observer"
        )
    authority = PolicyAuthority(owner, tenant=tenant)
    authority.install(retention_seconds=3600)
    grants = tuple(
        Grant(subject, "console", "reader", "ops", "internal", int(time()) + 86400)
        for subject in ("mira", "devon", "rowan")
    )
    rules = (Rule("reader", "GET", ("healthz",), "health:read", "ops", "internal"),)
    authority.publish(expected_version=0, grants=grants, rules=rules)
    changes = PolicyChanges(owner, tenant=tenant)
    changes.install()
    changes.assign("author", reviewer=False)
    changes.assign("reviewer", reviewer=True)
    with owner._transaction() as cur:
        cur.execute("GRANT USAGE ON SCHEMA maple_policy TO reporter")
        cur.execute(
            "GRANT SELECT(tenant,retention) " "ON maple_policy.state TO reporter"
        )
        cur.execute(
            "GRANT SELECT(node,allowed,recorded) "
            "ON maple_policy.decisions TO reporter"
        )
        cur.execute(
            "GRANT SELECT(id,author,base,approved,expires) "
            "ON maple_policy.changes TO reporter"
        )
    PolicyChanges(replace(owner, user="author"), tenant=tenant).propose(
        expected_version=1, grants=grants[:-1], rules=rules
    )
    for node, total in (("east", 18), ("central", 12), ("west", 8)):
        for n in range(total):
            if not authority.acknowledge(version=1, node=node, allowed=n % 11 != 0):
                raise RuntimeError("Missing lab decision")
    return replace(db, user="observer")


def _observations(path: Path, capacity: int = 100, *, tenant: str = TENANT) -> Ledger:
    """Synthetic metadata, never derived from job payloads."""
    ledger = Ledger(path, tenant, capacity=capacity)
    now = int(time() * 1000)
    events = []
    for i, (agent, workflow) in enumerate(
        [
            ("Atlas", "supplier-screening"),
            ("Cedar", "contract-review"),
            ("Birch", "invoice-matching"),
            ("Delta", "payment-checks"),
        ]
    ):
        suffix = f"-{i}" if i else ""
        trace = workflow + "-01"
        start = now - 10000 - 10000 * i
        events.extend(
            [
                Event(
                    tenant,
                    "dispatcher",
                    "dispatch" + suffix,
                    trace,
                    start,
                    "workflow",
                    "ok",
                    agent,
                    duration_ms=24,
                    score_bp=9500 - 100 * i,
                    workflow=workflow,
                ),
                usage(
                    Event(
                        tenant,
                        "model-pool",
                        "score" + suffix,
                        trace,
                        start + 30,
                        "model",
                        "ok",
                        agent,
                        model="fixture",
                        parent_id="dispatch" + suffix,
                        duration_ms=370 + i * 10,
                        workflow=workflow,
                    ),
                    1200 + i * 100,
                    180,
                    rates=RateCard("fixture", 1000, 3000, 0, 0),
                ),
                Event(
                    tenant,
                    "connector",
                    "lookup" + suffix,
                    trace,
                    start + 650,
                    "tool",
                    "error" if i == 0 else "ok",
                    agent,
                    parent_id="score" + suffix,
                    duration_ms=1500 if i == 0 else 95,
                    workflow=workflow,
                    retries=2 if i == 0 else 0,
                ),
            ]
        )
    ledger.append(events)
    return ledger


def _cluster(data: Path, stack: ExitStack) -> Database:
    _command(
        "initdb",
        "-D",
        str(data),
        "-U",
        "owner",
        "--auth-local=trust",
        "--auth-host=reject",
        "-E",
        "UTF8",
        "-c",
        "listen_addresses=",
        "-c",
        "unix_socket_directories=.",
        "-c",
        "port=5432",
    )
    return stack.enter_context(_server(data))


def _provision(
    tmp: Path,
    stack: ExitStack,
    tenant: str,
    workspace: str,
    *,
    unified: bool,
    workbench: bool,
    workflow_review: bool = False,
    native: bool = False,
    submissions: Submissions | None = None,
    graph_approval_key: str | None = None,
    environment: str = "development",
    home: Home | None = None,
) -> tuple[Database, Callable[[str], StudioData]]:
    """Prepare one private database and share its services only within this scope."""
    from tools._studio_data import StudioData

    data = tmp / "db"
    owner = _cluster(data, stack)
    runtime = prepare(
        owner,
        stack,
        workflow_review=workflow_review,
        incidents=workbench,
        tenant=tenant,
        workspace=workspace,
    )
    ledger = (
        _observations(tmp / "observe.db", 256 if unified else 100, tenant=tenant)
        if native or workflow_review or workbench
        else None
    )
    ecosystem = None
    graph_lifecycle: Any = None
    if unified:
        from tools._studio_ecosystem import Lab

        # Keep Time Travel in its own owner-only database. Each environment
        # uses the temporary cluster for all workloads except recoverable runs.
        with closing(owner.connect()) as conn, closing(conn.cursor()) as cur:
            conn.autocommit = True
            cur.execute("CREATE DATABASE maple_time_travel")
            cur.execute("REVOKE ALL ON DATABASE maple_time_travel FROM PUBLIC")
        travel = replace(owner, database="maple_time_travel")
        travel.install()
        ecosystem = Lab(
            tmp,
            tenant,
            workspace,
            db=travel,
            ledger=ledger,
        )
        if home and submissions and environment in ("development", "staging"):
            from tools._studio_workflow_library import Library

            submissions.library = Library(home, tenant, workspace, environment)
        if graph_approval_key and environment in ("development", "staging"):
            from tests._studio_graph_lifecycle import Lifecycle

            execution_db = None
            reopened = False
            if home and home.recover:
                from tests._studio_graph_cluster import execution

                execution_db, reopened = execution(
                    home, stack, tenant, workspace, environment
                )
            graph_lifecycle = Lifecycle(
                replace(owner, database="workflows"),
                stack,
                tenant,
                workspace,
                environment,
                graph_approval_key,
                execution=execution_db,
                reopened=reopened,
            )
            if home:
                graph_lifecycle = home.bind(ecosystem, environment, graph_lifecycle)
    installed = None
    extensions = None
    distributed = None
    campaign = None
    if workbench and ledger is not None:
        from tests._studio_campaign import seed_campaign
        from tests._studio_connect_lab import lab_connect
        from tools._studio_connect import lab_installation
        from tools._studio_extensions import lab_extensions

        extensions = lab_extensions(tenant, workspace)
        distributed = lab_connect(tenant, workspace, tmp)
        installed = lab_installation(tenant, workspace)
        campaign = seed_campaign(
            replace(owner, database=runtime.database), tenant, workspace, tmp
        )
        # Independent synthetic baseline for the preceding Observe window.
        ledger.append(
            [
                replace(
                    event,
                    timestamp_ms=event.timestamp_ms - 1_200_000,
                    event_id="prior-" + event.event_id,
                    parent_id="prior-" + event.parent_id if event.parent_id else "",
                    trace_id="prior-" + event.trace_id,
                    score_bp=9800 if event.score_bp is not None else None,
                )
                for event in ledger.read()
            ]
        )
        ledger.append(
            [
                Event(
                    tenant,
                    "campaign",
                    case["id"],
                    case["id"],
                    int(time() * 1000),
                    "workflow",
                    "ok",
                    case["worker"],
                    workflow="evaluation",
                    score_bp=10000 if case["passed"] else 0,
                )
                for case in campaign.report(tenant, workspace)["cases"]
            ]
        )

    def make_source(role: str) -> StudioData:
        source = StudioData(
            tenant=tenant,
            workspace=workspace,
            role=role,
            operator=replace(owner, user=role),
            reporting=replace(owner, user="reporter"),
            runtime=runtime,
            ledger=ledger,
            installed=installed,
            extensions=extensions,
            distributed=distributed.binding if distributed else None,
        )
        if distributed is not None and role == "author":
            setattr(source, "lab_connect_change", distributed.change)
        if ecosystem is not None:
            setattr(source, "lab_ecosystem", ecosystem.request)
            setattr(source, "lab_fleet", ecosystem.fleet_request)
            setattr(source, "lab_harness", ecosystem.harness_request)
            setattr(source, "lab_graph", ecosystem.graph_request)
        if graph_lifecycle is not None:
            setattr(source, "lab_graph_lifecycle", graph_lifecycle.request)
        if submissions is not None:
            setattr(source, "lab_submissions", submissions.request)
            if submissions.library is not None:
                setattr(source, "lab_workflow_library", True)
            setattr(source, "lab_review_workspace", submissions.review_workspace)
        if campaign is not None:
            setattr(
                source,
                "lab_nodes",
                {
                    (
                        workspace,
                        "supplier-notice",
                        "1",
                        "notify",
                    ): "notice-gateway"
                },
            )
            setattr(source, "lab_campaign", campaign)
        return source

    return owner, make_source


def _project_sources(
    scopes: ExitStack,
    approval_key: str,
    graph_approval_key: str,
    org: str,
    name: str,
    environment: str,
    home: Home | None = None,
) -> dict[str, StudioData]:
    """Create a complete disposable environment, closing partial state on failure."""
    from tests._studio_submissions import Submissions

    if environment not in ("development", "staging", "production"):
        raise ValueError("Unknown environment")
    # Scope the review digest independently even for identical workflow inputs.
    review_workspace = f"{environment}--{name}"
    with ExitStack() as child:
        tmp = child.enter_context(tempfile.TemporaryDirectory(prefix="project-"))
        _, make_source = _provision(
            Path(tmp),
            child,
            org,
            name,
            unified=True,
            workbench=True,
            graph_approval_key=graph_approval_key,
            environment=environment,
            home=home,
            submissions=Submissions(
                org, name, approval_key, review_workspace=review_workspace
            ),
        )
        result = {}
        for role in ("author", "reviewer"):
            source = make_source(role)
            child.callback(source.close)
            source.snapshot()
            result[role] = source
        scopes.enter_context(child.pop_all())
        return result


def main() -> None:
    from tools._studio_auth import create_local
    from tools._studio_data import StudioData
    from tools._studio_directory import Directory
    from tools._studio_identity import Admin, Identity
    from tools.management_studio import StudioServer

    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--unified",
        action="store_true",
        help="Offline Studio ecosystem with reviewed submissions",
    )
    modes.add_argument(
        "--local",
        action="store_true",
        help="Disposable password and authenticator enrollment",
    )
    modes.add_argument("--identity-test", action="store_true", help=argparse.SUPPRESS)
    modes.add_argument(
        "--directory",
        action="store_true",
        help="Private tenant directory and three MFA profiles",
    )
    modes.add_argument(
        "--shared",
        action="store_true",
        help="Shared directory, second administrator and managed test issuer",
    )
    modes.add_argument(
        "--native",
        action="store_true",
        help="Relational directory with emergency containment",
    )
    modes.add_argument(
        "--workflow-review",
        action="store_true",
        help="Disposable workflow reviewer with a separate approval key",
    )
    modes.add_argument(
        "--workbench",
        action="store_true",
        help="Local comparison, connector and evaluation evidence",
    )
    modes.add_argument(
        "--submissions",
        action="store_true",
        help="Separate disposable two-role workflow review and synthetic execution",
    )
    parser.add_argument(
        "--review-receipts",
        type=Path,
        metavar="DIR",
        help=(
            "Archive redacted decisions in a private POSIX directory "
            "(requires --submissions)"
        ),
    )
    parser.add_argument(
        "--graph-home",
        type=Path,
        help="Existing dedicated private directory for synthetic graph projects",
    )
    parser.add_argument(
        "--recover-graphs",
        action="store_true",
        help="Retain synthetic graph runs for fresh review on restart.",
    )
    args = parser.parse_args()
    if args.recover_graphs and not (args.unified and args.graph_home):
        parser.error("--recover-graphs requires --unified and --graph-home")
    if args.graph_home and not args.unified:
        parser.error("--graph-home requires --unified")
    if args.unified:
        args.workbench = args.submissions = True
    if args.review_receipts is not None and (not args.submissions or args.unified):
        parser.error("--review-receipts requires --submissions")
    endpoints: dict[str, Any] = {}
    if args.unified:
        endpoints["graphApprovalKey"] = secrets.token_urlsafe(32)
    submissions = None
    if args.submissions:
        from tests._studio_submissions import Submissions

        endpoints["approvalKey"] = secrets.token_urlsafe(32)
        try:
            submissions = Submissions(
                TENANT,
                WORKSPACE,
                endpoints["approvalKey"],
                receipts=args.review_receipts,
            )
        except (ValueError, OSError):
            parser.error(
                "--review-receipts requires an existing owner-only "
                "POSIX directory (0700)"
            )

    from tools._studio_control import Control
    from tools._studio_custody import Custody
    from tools._studio_dispatch import Queue
    from tools._studio_lifecycle import Life
    from tools._studio_native import NativeDirectory
    from tools._studio_pg_scheduler import PgLedger
    from tools._studio_placement import initial

    with tempfile.TemporaryDirectory(prefix="studio-") as tmp, ExitStack() as stack:
        home = None
        if args.unified:
            from tools._studio_graph_home import Home

            directory_path = args.graph_home or (Path(tmp) / "graphs")
            if not args.graph_home:
                directory_path.mkdir(mode=0o700)
            home = Home(
                directory_path,
                stack,
                bool(args.graph_home),
                recover=args.recover_graphs,
            )
        owner, make_source = _provision(
            Path(tmp),
            stack,
            TENANT,
            WORKSPACE,
            unified=args.unified,
            workbench=args.workbench,
            workflow_review=args.workflow_review,
            native=args.native,
            submissions=submissions,
            graph_approval_key=endpoints.get("graphApprovalKey"),
            home=home,
        )
        router = None
        if args.unified:
            from tools._studio_project_router import lab_router

            # All listener threads must drain before any scope starts closing.
            scopes = stack.enter_context(ExitStack())

            def factory(org: str, name: str, environment: str) -> dict[str, StudioData]:
                return _project_sources(
                    scopes,
                    endpoints["approvalKey"],
                    endpoints["graphApprovalKey"],
                    org,
                    name,
                    environment,
                    home,
                )

            assert home is not None
            router = lab_router(home.path, stack, factory)
            for role_name in ("author", "reviewer"):
                last = router.catalog.request(role_name, router.catalog.default, {})[
                    "last"
                ]
                if last and last != router.catalog.default:
                    router._source(role_name, last)
        directory: Directory | None = None
        org = ""
        actor = "admin"
        if args.shared or args.native:
            from tools._studio_shared import SharedDirectory

            path = Path(tmp) / "shared.json"
            path.touch(mode=0o600)
            path.write_text(
                json.dumps(
                    dict(
                        user=owner.user,
                        database=owner.database,
                        unix_sock=owner.unix_sock,
                        key=secrets.token_hex(32),
                    )
                )
            )
            if args.native:
                directory = NativeDirectory(path, TENANT, create=True)
            else:
                directory = SharedDirectory(path, TENANT, create=True)
            actor = "admin:administrator"
        elif args.directory:
            directory = Directory(Path(tmp) / "accounts.db", TENANT, create=True)
        if directory:
            org = directory.change(
                actor,
                0,
                dict(op="organization", name="Procurement", workspace=WORKSPACE),
            )
        if args.native:
            scheduler = PgLedger(owner, TENANT, WORKSPACE)
            scheduler.install()
            policy = dict(
                hosts=dict(east=dict(tenant=TENANT, skill="square", slots=1)),
                quotas={TENANT: 1},
                attempts=1,
            )
            jobs = [
                dict(id=f"job{n}", tenant=TENANT, skill="square", value=n)
                for n in range(3)
            ]
            lifecycle = Life(owner, TENANT, WORKSPACE)
            lifecycle.install(policy, "local", secrets.token_hex(32))
            lifecycle.stage(secrets.token_hex(32))
            lifecycle.submit("demo", jobs)
            leader = secrets.token_hex(16)
            scheduler.write(
                leader, scheduler.acquire(leader, 1), 0, initial(policy, jobs)
            )
        roles = ["author", "reviewer"]
        if directory:
            roles.append("administrator")
        if args.shared or args.native:
            roles.append("approver")
        if args.native:
            roles.append("responder")
        for role in roles:
            source: StudioData | Admin
            if directory and role in ("administrator", "approver", "responder"):
                source = Admin(
                    Custody(directory.path, TENANT) if args.native else directory
                )
            else:
                source = make_source(role)
                if args.workflow_review and role == "reviewer":
                    from tests._studio_approval import LabReview

                    key = secrets.token_urlsafe(32)
                    endpoints["approvalKey"] = key
                    setattr(source, "lab_review", LabReview(source, key))
            source.snapshot()
            identity = None
            issuer = None
            info: dict[str, str] = {}
            if (
                args.identity_test
                and role == "reviewer"
                and isinstance(source, StudioData)
            ):
                from tests.studio_issuer import start

                issuer = start(Path(tmp), stack)
                identity = issuer.identity(source)
                info = dict(pin=issuer.pin, provider=issuer.url)
            elif args.local or args.identity_test or directory:
                password = secrets.token_urlsafe(20)
                settings = create_local(role, password, secrets.token_bytes(20))
                config: dict[str, Any] = dict(
                    mode="local",
                    tenant=TENANT,
                    workspace=source._workspace,
                    operator="admin" if isinstance(source, Admin) else role,
                    role=source.role,
                    settings=settings,
                )
                managed = None
                if directory and not isinstance(source, Admin):
                    version = directory.snapshot()["version"]
                    user = directory.change(
                        actor,
                        version,
                        dict(op="user", org=org, username=role, active=True),
                    )
                    grant = directory.change(
                        actor,
                        version + 1,
                        dict(op="role", org=org, name=role.title(), access=role),
                    )
                    ticket = directory.change(
                        actor,
                        version + 2,
                        dict(op="assign", id=user, operator=role, role=grant),
                    )
                    config["member"] = user
                    if args.shared or args.native:
                        directory.change(
                            "admin:approver", version + 2, dict(op="approve", id=ticket)
                        )
                    managed = type(directory)(directory.path, TENANT)
                if isinstance(source, Admin) and isinstance(source.directory, Custody):
                    source.directory.register(
                        "admin:" + role,
                        settings,
                        minutes=15 if role == "responder" else 0,
                    )
                identity = Identity(source, config, directory=managed)
                info = dict(
                    username=role, password=password, setup_key=settings["secret"]
                )
                if (
                    (args.shared or args.native)
                    and role == "reviewer"
                    and isinstance(source, StudioData)
                ):
                    from tests.studio_issuer import start

                    issuer = start(Path(tmp), stack)
                    identity = issuer.identity(source, directory=managed, member=user)
                    info = dict(pin=issuer.pin, provider=issuer.url)
            control = None
            if args.native and identity and isinstance(source, StudioData):
                journal = Path(tmp) / "fleet.db"
                thresholds = dict(
                    queue=3, errors=1, capacity=80, slo_bp=9990, sla_bp=9900
                )
                rules = json.dumps(
                    dict(east=thresholds, west=dict(thresholds, queue=5, errors=2))
                )
                control = Control(journal, "east", rules, identity)
                control.scheduler = scheduler
                control.lifecycle = lifecycle
                control.queue = Queue(Path(tmp) / "delivery.db", "synthetic-east")
                if role == "author":
                    # A real second runtime supplies a single peer observation.
                    with ExitStack() as peer:
                        west = _cluster(Path(tmp) / "west", peer)
                        remote = StudioData(
                            tenant=TENANT,
                            workspace=WORKSPACE,
                            role=role,
                            operator=replace(west, user=role),
                            reporting=replace(west, user="reporter"),
                            runtime=prepare(west, peer),
                        )
                        peer.callback(remote.close)
                        Control(journal, "west", rules, identity).collect(
                            remote.operations()
                        )

                    def refused(_: dict) -> None:
                        raise ValueError("Synthetic receiver rejection")

                    control.collect(source.operations())
                    entries = control.report("author")["outbox"]
                    now = int(time() * 1000)
                    control.queue.ingest(entries, now)
                    if (
                        control.queue.deliver(refused, now) != "dead"
                        or control.queue.deliver(lambda _: None, now) != "sent"
                    ):
                        raise RuntimeError("Missing synthetic quarantine")
            server = stack.enter_context(
                StudioServer(source, identity=identity, control=control)
            )
            if router is not None:
                router.attach(server)
            if issuer:
                issuer.redirect = server.origin + "/auth/callback"
            thread = Thread(target=server.serve_forever)
            thread.start()
            stack.callback(thread.join)
            stack.callback(server.shutdown)
            endpoints[role] = (
                dict(url=server.origin, **info)
                if identity
                else [server.origin, server.token]
            )
        print(json.dumps(endpoints), flush=True)
        input()


if __name__ == "__main__":
    main()
