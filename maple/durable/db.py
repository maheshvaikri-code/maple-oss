# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""The PostgreSQL authority. Only the deployment owner installs or grants."""

import hashlib
import os
import re
import ssl
import stat
import sys
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, ContextManager, Iterator, Optional, Tuple


def invalid_text(value: str) -> bool:
    """PostgreSQL UTF-8 text cannot carry NUL or surrogate code points."""
    return re.search(r"[\0\ud800-\udfff]", value) is not None


class DurableError(Exception):
    """Stable public failure code without database details or credentials."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_BASE_SQL = """
CREATE SCHEMA IF NOT EXISTS maple_v1;
REVOKE ALL ON SCHEMA maple_v1 FROM PUBLIC;
CREATE TABLE IF NOT EXISTS maple_v1.grants(
    principal text NOT NULL, workspace text NOT NULL, role_name text NOT NULL,
    capability text NOT NULL,
    PRIMARY KEY(principal,workspace,role_name,capability)
);
CREATE OR REPLACE FUNCTION maple_v1.allowed(ws text, role_name text,
    capability_name text DEFAULT '') RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,maple_v1,pg_temp
AS $sql$
 SELECT EXISTS (SELECT FROM maple_v1.grants g
  WHERE g.principal=session_user AND g.workspace=$1
    AND g.role_name=$2 AND g.capability=$3)
$sql$;
CREATE OR REPLACE FUNCTION maple_v1.check_runtime() RETURNS jsonb
LANGUAGE sql STABLE AS $$ SELECT jsonb_build_object('version',1) $$;
"""


# The ordered v1 bundle predates the ledger. Keep its inputs immutable.
# Append future changes as new revisions, including corrective changes.
_LEDGER = """CREATE TABLE maple_v1.schema_migrations (
    revision integer PRIMARY KEY CHECK (revision > 0),
    digest text NOT NULL CHECK (length(digest)=64),
    installed_at timestamptz NOT NULL DEFAULT clock_timestamp()
)"""
_TABLES = {
    "schema_migrations": "revision digest installed_at",
    "agents": "workspace agent_id incarnation principal capabilities expires_at",
    "capacity": "workspace max_active",
    "definitions": "workspace workflow version plan",
    "events": (
        "run_id revision kind principal occurred_at task_id reason stage "
        "action generation agent_id"
    ),
    "grants": "principal workspace role_name capability",
    "guard_events": "workspace rid seq generation event actor recorded evidence",
    "guard_plans": "workspace cap fingerprint active",
    "guard_runs": (
        "workspace rid cap submitter inputs checkpoint state generation "
        "holder incarnation expires request_id binding reviewer approved_until intent"
    ),
    "runs": (
        "run_id workspace principal submission_key workflow version payload "
        "created_at state revision stage approved_until cancellation"
    ),
    "tasks": (
        "task_id run_id stage name policy state available_at started_at "
        "generation agent_id incarnation lease_until output"
    ),
}


_KEYS = {
    ("schema_migrations", "PRIMARY KEY (revision)"),
    ("agents", "PRIMARY KEY (workspace, agent_id)"),
    ("capacity", "PRIMARY KEY (workspace)"),
    ("definitions", "PRIMARY KEY (workspace, workflow, version)"),
    ("events", "PRIMARY KEY (run_id, revision)"),
    ("grants", "PRIMARY KEY (principal, workspace, role_name, capability)"),
    ("guard_events", "PRIMARY KEY (workspace, rid, seq)"),
    ("guard_plans", "PRIMARY KEY (workspace, cap)"),
    ("guard_runs", "PRIMARY KEY (workspace, rid)"),
    ("runs", "PRIMARY KEY (run_id)"),
    ("runs", "UNIQUE (workspace, principal, submission_key)"),
    ("tasks", "PRIMARY KEY (task_id)"),
    ("tasks", "UNIQUE (run_id, stage, name)"),
    ("events", "FOREIGN KEY (run_id) REFERENCES maple_v1.runs(run_id)"),
    ("tasks", "FOREIGN KEY (run_id) REFERENCES maple_v1.runs(run_id)"),
    (
        "guard_events",
        "FOREIGN KEY (workspace, rid) REFERENCES maple_v1.guard_runs(workspace, rid)",
    ),
    (
        "guard_runs",
        "FOREIGN KEY (workspace, cap) REFERENCES maple_v1.guard_plans(workspace, cap)",
    ),
    (
        "runs",
        "FOREIGN KEY (workspace, workflow, version) REFERENCES "
        "maple_v1.definitions(workspace, workflow, version)",
    ),
}


def _verify_catalog(cur: Any) -> None:
    # Pin qualification of referenced tables in the deparsed constraints.
    cur.execute("SET LOCAL search_path=pg_catalog")
    cur.execute("""
        SELECT r.relname, pg_get_constraintdef(c.oid)
          FROM pg_constraint c JOIN pg_class r ON r.oid=c.conrelid
         WHERE r.relnamespace='maple_v1'::regnamespace
           AND c.contype IN ('p','u','f') AND c.convalidated
    """)
    if not _KEYS.issubset(tuple(row) for row in cur.fetchall()):
        raise DurableError("SCHEMA_INCOMPLETE")
    # Optional extensions add separate objects in this namespace.
    cur.execute("""
        SELECT c.relname, array_agg(a.attname::text ORDER BY a.attnum)
          FROM pg_catalog.pg_class c
          JOIN pg_catalog.pg_namespace n ON c.relnamespace=n.oid
          JOIN pg_catalog.pg_attribute a ON a.attrelid=c.oid
         WHERE n.nspname='maple_v1' AND c.relkind='r'
           AND c.relowner=current_user::regrole AND c.relpersistence='p'
           AND a.attnum>0 AND NOT a.attisdropped
         GROUP BY c.relname
    """)
    columns = dict(cur.fetchall())
    if any(columns.get(name) != expected.split() for name, expected in _TABLES.items()):
        raise DurableError("SCHEMA_INCOMPLETE")
    cur.execute("""
        SELECT p.proname FROM pg_catalog.pg_proc p
          JOIN pg_catalog.pg_namespace n ON p.pronamespace=n.oid
         WHERE n.nspname='maple_v1' AND p.proowner=current_user::regrole
           AND p.prokind='f'
    """)
    installed = {row[0] for row in cur.fetchall()}
    required = {
        "withdraw_agent",
        "require_worker",
        "lock_task",
        "allowed",
        "check_runtime",
        "register_agent",
        "route_live",
        "matches_definition",
        "record_event",
        "renew_agent",
        "discover_agents",
        "advance_stage",
        "checked_json",
        "submit_run",
        "runtime_stats",
        "guard_action",
        "read_run",
        "claim_task",
        "renew_task",
        "finish_task",
        "decide_run",
    }
    if not required.issubset(installed):
        raise DurableError("SCHEMA_INCOMPLETE")


def _digest(statements: Tuple[str, ...]) -> str:
    data = hashlib.sha256()
    for statement in statements:
        encoded = statement.encode("utf-8")
        data.update(len(encoded).to_bytes(8, "big"))
        data.update(encoded)
    return data.hexdigest()


def _migrations() -> Tuple[Tuple[str, Tuple[str, ...]], ...]:
    from .registry import REGISTRY_SQL

    scripts = tuple(
        Path(__file__).with_name(name).read_text(encoding="utf8")
        for name in ("schema.sql", "stats.sql", "guarded.sql")
    )
    return (
        (
            "80dfc8d034af73cfce724e5a3e47a982c007d3e6145032d535956124f6781b28",
            (_BASE_SQL, REGISTRY_SQL, *scripts),
        ),
    )


def _install(cur: Any, migrations: Tuple[Tuple[str, Tuple[str, ...]], ...]) -> None:
    cur.execute("SELECT pg_catalog.pg_advisory_xact_lock(182731109)")
    cur.execute(
        "SELECT 1 FROM pg_catalog.pg_namespace WHERE nspname='maple_v1' "
        "AND nspowner<>current_user::regrole"
    )
    if cur.fetchone():
        raise DurableError("UNTRUSTED_SCHEMA")
    cur.execute(
        "SELECT c.relkind, c.relowner=current_user::regrole "
        "FROM pg_catalog.pg_class c WHERE c.oid="
        "pg_catalog.to_regclass('maple_v1.schema_migrations')"
    )
    ledger = cur.fetchone()
    applied = []
    if ledger:
        if ledger[0] != "r" or not ledger[1]:
            raise DurableError("UNTRUSTED_SCHEMA")
        cur.execute(
            "SELECT revision,digest FROM maple_v1.schema_migrations ORDER BY revision"
        )
        applied = list(cur.fetchall())
        if not applied or len(applied) > len(migrations):
            raise DurableError("SCHEMA_VERSION_MISMATCH")
    else:
        cur.execute("CREATE SCHEMA IF NOT EXISTS maple_v1")
        cur.execute(_LEDGER)
    for revision, (digest, statements) in enumerate(migrations, 1):
        if _digest(statements) != digest:
            raise DurableError("MIGRATION_CHECKSUM_MISMATCH")
        if revision <= len(applied):
            if tuple(applied[revision - 1]) != (revision, digest):
                raise DurableError("SCHEMA_VERSION_MISMATCH")
            continue
        for statement in statements:
            cur.execute(statement)
        cur.execute(
            "INSERT INTO maple_v1.schema_migrations(revision,digest) VALUES (%s,%s)",
            (revision, digest),
        )
    _verify_catalog(cur)
    cur.execute("REVOKE ALL ON SCHEMA maple_v1 FROM PUBLIC")
    cur.execute("REVOKE ALL ON maple_v1.schema_migrations FROM PUBLIC")
    cur.execute("REVOKE ALL ON ALL FUNCTIONS IN SCHEMA maple_v1 FROM PUBLIC")


@dataclass(frozen=True)
class Database:
    """A new bounded connection per transaction. TCP always verifies the host."""

    user: str
    database: str
    unix_sock: Optional[str] = None
    host: Optional[str] = None
    port: int = 5432
    ca: Optional[str] = None
    password: Optional[str] = field(default=None, repr=False)

    @classmethod
    def from_env(cls) -> "Database":
        try:
            return cls(
                user=os.environ["MAPLE_PG_USER"],
                database=os.environ["MAPLE_PG_DATABASE"],
                unix_sock=os.getenv("MAPLE_PG_SOCKET"),
                host=os.getenv("MAPLE_PG_HOST"),
                port=int(os.getenv("MAPLE_PG_PORT", "5432")),
                ca=os.getenv("MAPLE_PG_CA"),
                password=os.getenv("MAPLE_PG_PASSWORD"),
            )
        except (KeyError, ValueError):
            raise DurableError("INVALID_DATABASE_CONFIG") from None

    def connect(self) -> Any:
        if sys.version_info < (3, 11):
            raise DurableError("DURABLE_REQUIRES_PYTHON_311")
        try:
            from pg8000 import dbapi
        except ImportError:
            raise DurableError("DURABLE_DRIVER_MISSING") from None
        if (
            bool(self.host) == bool(self.unix_sock)
            or not self.user
            or not self.database
            or not 1 <= self.port <= 65535
        ):
            raise DurableError("INVALID_DATABASE_CONFIG")
        if self.unix_sock:
            sock = Path(self.unix_sock)
            try:
                directory = sock.parent.stat()
                if (
                    not sock.is_absolute()
                    or directory.st_mode & 0o077
                    or directory.st_uid != os.geteuid()
                    or not stat.S_ISSOCK(sock.lstat().st_mode)
                ):
                    raise DurableError("UNSAFE_SOCKET")
            except (OSError, AttributeError):
                raise DurableError("UNSAFE_SOCKET") from None
        try:
            return dbapi.connect(
                user=self.user,
                database=self.database,
                unix_sock=self.unix_sock,
                host=self.host,
                port=self.port,
                password=self.password,
                ssl_context=(
                    ssl.create_default_context(cafile=self.ca) if self.host else False
                ),
                timeout=10,
                application_name="maple-durable",
                startup_params={
                    "statement_timeout": "8000",
                    "lock_timeout": "3000",
                    "synchronous_commit": "on",
                    "client_min_messages": "warning",
                },
            )
        except (dbapi.Error, OSError, ValueError):
            raise DurableError("DATABASE_UNAVAILABLE") from None

    def _connection(self) -> ContextManager[Any]:
        return closing(self.connect())

    @contextmanager
    def _transaction(self) -> Iterator[Any]:
        connection = self._connection()
        from pg8000 import dbapi

        try:
            with connection as conn:
                with closing(conn.cursor()) as cur:
                    yield cur
                # PostgreSQL may finish COMMIT locally with a WARNING when
                # synchronous replication is interrupted. pg8000 records
                # notices separately. Never acknowledge an uncertain commit.
                conn.notices.clear()
                conn.commit()
                if any(
                    notice.get(b"V", notice.get(b"S")) == b"WARNING"
                    or notice.get(b"C", b"").startswith(b"01")
                    for notice in conn.notices
                ):
                    raise DurableError("COMMIT_UNCONFIRMED")
        except UnicodeError:
            raise DurableError("INVALID_TEXT") from None
        except (dbapi.Error, OSError) as exc:
            # Closing a failed transaction rolls it back. Lost commit
            # responses must be resolved with the same submission key.
            detail = exc.args[0] if exc.args else None
            code = "DATABASE_ERROR"
            if isinstance(detail, dict):
                message = detail.get("M", "")
                if detail.get("C") == "42501":
                    code = "FORBIDDEN"
                elif detail.get("C") == "P0001" and re.fullmatch(
                    "[A-Z][A-Z0-9_]{1,63}", message
                ):
                    code = message
            raise DurableError(code) from None

    def call(self, name: str, *args: Any) -> Any:
        """Invoke a versioned routine with bound text arguments."""
        if not re.fullmatch("[a-z][a-z_]{0,62}", name):
            raise DurableError("INVALID_OPERATION")
        slots = ",".join(["%s::text"] * len(args))
        values = tuple(str(v) for v in args)
        if any(invalid_text(v) for v in values):
            raise DurableError("INVALID_TEXT")
        with self._transaction() as cur:
            if name == "submit_run":
                # An earlier authority could acknowledge a locally committed
                # receipt during a standby outage. Require its migration first.
                cur.execute(
                    "SELECT EXISTS (SELECT FROM pg_catalog.pg_proc "
                    "WHERE oid=pg_catalog.to_regprocedure("
                    "'maple_v1.submit_run(pg_catalog.text,pg_catalog.text,"
                    "pg_catalog.text,pg_catalog.text,pg_catalog.text,pg_catalog.text)')"
                    " AND 'maple.replay_barrier=1'=ANY(proconfig))"
                )
                if not cur.fetchone()[0]:
                    raise DurableError("SCHEMA_UPGRADE_REQUIRED")
            cur.execute(f"SELECT maple_v1.{name}({slots})", values)
            return cur.fetchone()[0]

    def install(self) -> None:
        """Explicit transactional bootstrap for the dedicated schema owner."""
        migrations = _migrations()
        with self._transaction() as cur:
            _install(cur, migrations)

    def grant(
        self, principal: str, workspace: str, role: str, capability: str = ""
    ) -> None:
        """Bind an existing login to one scoped permission. Owner only."""
        if (
            not re.fullmatch("[a-z_][a-z0-9_]{0,62}", principal)
            or not re.fullmatch("[A-Za-z0-9_-]{1,100}", workspace)
            or role not in {"worker", "approver", "operator", "submitter"}
            or (
                role == "worker"
                and not re.fullmatch("[A-Za-z0-9_@.-]{1,160}", capability)
            )
            or (role != "worker" and capability != "")
        ):
            raise DurableError("INVALID_GRANT")
        with self._transaction() as cur:
            cur.execute(
                "SELECT 1 FROM pg_roles WHERE rolname=%s AND rolcanlogin", (principal,)
            )
            if not cur.fetchone():
                raise DurableError("INVALID_GRANT")
            cur.execute(
                "INSERT INTO maple_v1.grants VALUES (%s,%s,%s,%s) "
                "ON CONFLICT DO NOTHING",
                (principal, workspace, role, capability),
            )
            cur.execute(f'GRANT USAGE ON SCHEMA maple_v1 TO "{principal}"')
            cur.execute(
                f'GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA maple_v1 TO "{principal}"'
            )

    def define(self, workspace: str, workflow: str, version: str, steps: Any) -> None:
        """Pin the approved plan. Changes require a new version."""
        from .client import definition

        plan = definition(workflow, version, steps)
        with self._transaction() as cur:
            cur.execute(
                "INSERT INTO maple_v1.definitions VALUES(%s,%s,%s,%s::jsonb) "
                "ON CONFLICT DO NOTHING",
                (workspace, workflow, version, plan),
            )
            cur.execute(
                "SELECT 1 FROM maple_v1.definitions WHERE workspace=%s "
                "AND workflow=%s AND version=%s AND plan=%s::jsonb",
                (workspace, workflow, version, plan),
            )
            if not cur.fetchone():
                raise DurableError("VERSION_CONFLICT")
