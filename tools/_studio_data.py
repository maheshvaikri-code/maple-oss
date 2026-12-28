"""Private, single-tenant Studio projections and policy actions (ADR 230)."""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import asdict
from time import time
from typing import TYPE_CHECKING, Any
from uuid import UUID

from maple.durable import Database, DurableError
from maple.observe import Ledger
from maple.security._authority import PolicyAuthority
from maple.security._policy_changes import PolicyChanges
from maple.security._policy_watch import Snapshot
from maple.security.governance import Grant, Rule
from tools import governance_console
from tools._studio_monitor import Monitor
from tools._studio_telemetry import telemetry

if TYPE_CHECKING:
    from tools._studio_connect import Installed
    from tools._studio_distributed_connect import Distributed
    from tools._studio_extensions import Extensions


def _parse(draft: dict[str, Any]) -> Snapshot:
    """Validate the JSON representation in memory without persisting a draft."""
    try:
        if (
            not isinstance(draft, dict)
            or set(draft) != {"tenant", "version", "grants", "rules"}
            or not isinstance(draft["grants"], list)
            or not isinstance(draft["rules"], list)
            or any(not isinstance(r["path"], list) for r in draft["rules"])
            or len(json.dumps(draft, separators=(",", ":"))) > 1024**2
        ):
            raise ValueError("Expected a policy snapshot up to 1 MiB")
        grants = tuple(Grant(**item) for item in draft["grants"])
        rules = tuple(
            Rule(**{**item, "path": tuple(item["path"])}) for item in draft["rules"]
        )
        snapshot = Snapshot(draft["tenant"], draft["version"], grants, rules)
    except (KeyError, TypeError, RecursionError) as exc:
        raise ValueError("Invalid policy fields") from exc
    if len(set(grants)) != len(grants) or len(set(rules)) != len(rules):
        raise ValueError("Duplicate policy entry")
    return snapshot


class StudioData:
    """Use a Phase 11 login and two dedicated, read-only reporting logins."""

    def __init__(
        self,
        *,
        tenant: str,
        workspace: str,
        operator: Database,
        reporting: Database,
        runtime: Database,
        role: str,
        ledger: Ledger | None = None,
        installed: Installed | None = None,
        extensions: Extensions | None = None,
        distributed: Distributed | None = None,
    ) -> None:
        if role not in ("author", "reviewer") or not re.fullmatch(
            "[A-Za-z0-9_-]{1,100}", workspace
        ):
            raise ValueError("Invalid Studio role or workspace")
        if (
            operator.user == reporting.user
            or operator.database == runtime.database
            or (operator.host, operator.port, operator.unix_sock, operator.database)
            != (reporting.host, reporting.port, reporting.unix_sock, reporting.database)
        ):
            raise ValueError("Expected separate operator, reporting and runtime access")
        self.role = role
        self._workspace = workspace
        self._tenant = tenant
        self._operator = operator
        self._reporting = reporting
        self._runtime = runtime
        if ledger is not None and ledger.tenant != tenant:
            raise ValueError("Observe tenant mismatch")
        self._ledger = ledger
        self._installed = installed
        self._extensions = extensions
        self._distributed = distributed
        self._monitor = Monitor(
            runtime,
            reporting,
            tenant,
            workspace,
            (lambda now: telemetry(ledger, tenant, now)) if ledger else None,
        )

    def evidence(self, kind: str) -> dict[str, Any] | None:
        """Read a pinned source without accepting client-selected scope or paths."""
        self._changes().current()
        if kind == "comparison":
            if self._ledger is None:
                return None
            from tools._studio_comparison import compare_windows

            return compare_windows(self._ledger, self._tenant, int(time() * 1000))
        if kind in ("extensions", "distributed"):
            binding = self._extensions if kind == "extensions" else self._distributed
            return (
                binding.report(self._tenant, self._workspace)
                if binding is not None
                else None
            )
        if kind == "installed":
            return (
                self._installed.report(self._tenant, self._workspace)
                if self._installed is not None
                else None
            )
        if kind == "campaign":
            campaign = vars(self).get("lab_campaign")
            if campaign is None:
                return None
            report: dict[str, Any] = campaign.report(self._tenant, self._workspace)
            return report
        raise ValueError("Unknown evidence source")

    def operations(self) -> dict[str, Any]:
        """Enforce operator privileges before sampling the bound reporting sources."""
        self._changes()
        return self._monitor.sample()

    def close(self) -> None:
        self._monitor.close()

    def _changes(self) -> PolicyChanges:
        # Refuse owner credentials and mismatched roles even for read-only requests.
        with self._operator._transaction() as cur:
            cur.execute("""
                SELECT has_function_privilege(
                    'maple_policy.propose(text,bigint,jsonb,jsonb)', 'EXECUTE'),
                       has_function_privilege(
                    'maple_policy.decide(text,uuid,boolean)', 'EXECUTE'),
                       has_function_privilege(
                    'maple_policy.acknowledge(text,bigint,text,boolean)', 'EXECUTE')
                """)
            if tuple(cur.fetchone()) != (
                self.role == "author",
                self.role == "reviewer",
                False,
            ):
                raise DurableError("FORBIDDEN")
        return PolicyChanges(self._operator, tenant=self._tenant)

    def _recent_changes(self) -> list[dict[str, Any]]:
        with self._reporting._transaction() as cur:
            cur.execute("SET TRANSACTION READ ONLY")
            cur.execute(
                """
                SELECT id::text, author, base,
                       CASE WHEN approved THEN 'approved'
                            WHEN NOT approved THEN 'rejected' ELSE 'pending' END
                  FROM maple_policy.changes, maple_policy.state
                 WHERE tenant=%s AND expires>statement_timestamp()
                 ORDER BY expires DESC, id DESC LIMIT 100
                """,
                (self._tenant,),
            )
            return [
                dict(id=key, author=author, base=base, status=status)
                for key, author, base, status in cur.fetchall()
            ]

    def _activity(self) -> dict[str, Any]:
        with self._runtime._transaction() as cur:
            cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            cur.execute(
                """
                SELECT agent_id, capabilities, expires_at>transaction_timestamp()
                  FROM maple_v1.agents WHERE workspace=%s
                 ORDER BY agent_id LIMIT 100
                """,
                (self._workspace,),
            )
            agents = [
                dict(id=key, capabilities=caps, active=active)
                for key, caps, active in cur.fetchall()
            ]
            # The durable plan caps each run at 64 stages of 16 tasks.
            cur.execute(
                """
                WITH recent AS (
                    SELECT run_id, workflow, state, created_at
                      FROM maple_v1.runs WHERE workspace=%s
                     ORDER BY created_at DESC, run_id LIMIT 50
                )
                SELECT r.run_id, r.workflow, r.state, r.created_at,
                       t.name, t.stage, t.state, t.agent_id
                  FROM recent r LEFT JOIN maple_v1.tasks t USING(run_id)
                 ORDER BY r.created_at DESC, r.run_id, t.stage, t.name
                """,
                (self._workspace,),
            )
            runs: dict[str, dict[str, Any]] = {}
            for (
                key,
                workflow,
                state,
                created,
                name,
                stage,
                status,
                agent,
            ) in cur.fetchall():
                if key not in runs:
                    runs[key] = dict(
                        id=key,
                        workflow=workflow,
                        state=state,
                        created=created.isoformat(),
                        tasks=[],
                    )
                if name is not None:
                    runs[key]["tasks"].append(
                        dict(name=name, stage=stage, state=status, agent=agent)
                    )
        return {"agents": agents, "runs": list(runs.values())}

    def snapshot(self) -> dict[str, Any]:
        """Return sensitive access policy alongside bounded operational projections."""
        policy = Snapshot(self._tenant, *self._changes().current())
        return {
            **asdict(policy),
            "workspace": self._workspace,
            "role": self.role,
            "nodes": PolicyAuthority(self._reporting, tenant=self._tenant).report(),
            "changes": self._recent_changes(),
            **self._activity(),
        }

    def inspect(self, change: str) -> dict[str, object]:
        """Use the operator console's exact review and confirmation format."""
        if not isinstance(change, str) or str(UUID(change)) != change:
            raise ValueError("Expected a canonical change identifier")
        args = argparse.Namespace(tenant=self._tenant, action="inspect", change=change)
        return governance_console._run(args, self._changes())

    def propose(self, draft: dict[str, Any]) -> str:
        """Submit an exact replacement against the current published version."""
        if self.role != "author":
            raise ValueError("Author required")
        proposal = _parse(draft)
        changes = self._changes()
        current = Snapshot(self._tenant, *changes.current())
        if (
            proposal.tenant != self._tenant
            or proposal.version != current.version
            or proposal == current
        ):
            raise ValueError(
                "Expected a changed policy for the current tenant and version"
            )
        return changes.propose(
            expected_version=proposal.version,
            grants=proposal.grants,
            rules=proposal.rules,
        )

    def decide(self, change: str, *, approve: bool, confirmation: str) -> None:
        """Recheck the immutable proposal before a database-enforced decision."""
        if self.role != "reviewer" or type(approve) is not bool:
            raise ValueError("Reviewer and boolean decision required")
        review = self.inspect(change)
        if review["status"] != "pending" or review["confirmation"] != confirmation:
            raise ValueError("Expected confirmation of a pending change")
        self._changes().decide(change, approve=approve)
