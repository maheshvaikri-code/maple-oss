"""Least-privilege PostgreSQL readers for unattended fleet collection."""

from __future__ import annotations

import os
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Iterator

from maple.durable import Database, DurableError


@dataclass(frozen=True)
class Reader(Database):
    namespace: str = "maple_policy"

    @contextmanager
    def _transaction(self) -> Iterator[Any]:
        with super()._transaction() as cur:
            cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            cur.execute("SET LOCAL search_path=pg_catalog")
            cur.execute(
                """
                SELECT 1 FROM pg_roles r, pg_namespace n
                WHERE r.rolname=current_user AND current_user=session_user
                  AND r.rolname=%s AND n.nspname=%s AND r.rolcanlogin
                  AND NOT (r.rolsuper OR r.rolcreatedb OR r.rolcreaterole
                           OR r.rolreplication OR r.rolbypassrls)
                  AND NOT EXISTS (SELECT FROM pg_auth_members WHERE member=r.oid)
                  AND NOT has_database_privilege(r.oid,current_database(),'CREATE')
                  AND has_schema_privilege(r.oid,n.oid,'USAGE')
                  AND NOT has_schema_privilege(r.oid,n.oid,'CREATE')
                  AND NOT EXISTS (
                    SELECT FROM pg_proc p WHERE p.pronamespace=n.oid
                    AND has_function_privilege(r.oid,p.oid,'EXECUTE'))
                  AND NOT EXISTS (
                    SELECT FROM pg_class c WHERE c.relnamespace=n.oid
                    AND c.relkind IN ('r','p','v','f','m') AND (
                      c.relowner=r.oid OR has_table_privilege(r.oid,c.oid,
                         'INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER,REFERENCES')
                      OR has_any_column_privilege(r.oid,c.oid,'INSERT,UPDATE,REFERENCES')))
                """,
                (self.user, self.namespace),
            )
            if not cur.fetchone():
                raise ValueError("Expected a restricted reporting account")
            yield cur


def readers(runtime: Database) -> tuple[Reader, Reader]:
    workflow = Reader(**vars(runtime), namespace="maple_v1")
    policy = Reader(
        user=os.environ["MAPLE_REPORT_USER"],
        password=os.getenv("MAPLE_REPORT_PASSWORD"),
        database=os.environ["MAPLE_PG_DATABASE"],
        unix_sock=os.getenv("MAPLE_PG_SOCKET"),
        host=os.getenv("MAPLE_PG_HOST"),
        port=int(os.getenv("MAPLE_PG_PORT", "5432")),
        ca=os.getenv("MAPLE_PG_CA"),
    )
    for reader in (workflow, policy):
        try:
            with reader._transaction():
                pass
        except DurableError as exc:
            # An unreachable source remains observable. Every later read rechecks privileges.
            if exc.code != "DATABASE_UNAVAILABLE":
                raise
    return workflow, policy
