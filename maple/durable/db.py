# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""The PostgreSQL authority. Only the deployment owner installs or grants."""

import os
import re
import ssl
import stat
import sys
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator, Optional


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

    @contextmanager
    def _transaction(self) -> Iterator[Any]:
        conn = self.connect()
        from pg8000 import dbapi

        try:
            with closing(conn):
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
        from .registry import REGISTRY_SQL

        with self._transaction() as cur:
            cur.execute("SELECT pg_advisory_xact_lock(182731109)")
            cur.execute(
                "SELECT 1 FROM pg_namespace WHERE nspname='maple_v1' "
                "AND nspowner<>current_user::regrole"
            )
            if cur.fetchone():
                raise DurableError("UNTRUSTED_SCHEMA")
            cur.execute(_BASE_SQL)
            cur.execute(REGISTRY_SQL)
            for script in ("schema.sql", "stats.sql", "guarded.sql"):
                cur.execute(Path(__file__).with_name(script).read_text(encoding="utf8"))
            cur.execute("REVOKE ALL ON ALL FUNCTIONS IN SCHEMA maple_v1 FROM PUBLIC")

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
