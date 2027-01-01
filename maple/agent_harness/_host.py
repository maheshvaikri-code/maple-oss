# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""A synchronous supervisor. Callers authenticate principals before entry."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

from ._engine import Engine, Factory, Hook, Skill, _label
from ._journal import Journal

_Detail = dict[str, Any]


class AgentHarness:
    """Bind a private journal to an immutable, host-reviewed execution profile.

    The registration version must change whenever factory, hook or skill code
    changes. A new version requires a separate disposable journal.
    """

    @classmethod
    def synthetic(cls, path: Path) -> AgentHarness:
        """Use the disposable Studio identities and two offline specialists."""
        from ._lab import lab

        return lab(path)

    def __init__(
        self,
        path: Path,
        *,
        version: str,
        grants: Mapping[str, tuple[str, str, str]],
        routes: tuple[tuple[str, Factory], ...],
        skills: Mapping[str, Skill],
        team: tuple[str, ...],
        hooks: tuple[Hook, ...] = (),
        context_bytes: int = 2048,
        budget: int = 256,
        reserve: int = 128,
    ) -> None:
        _label(version)
        self._grants = dict(grants)
        if not self._grants:
            raise ValueError("missing grants")
        identities: set[tuple[str, str]] = set()
        for principal, grant in self._grants.items():
            _label(principal)
            if type(grant) is not tuple or len(grant) != 3:
                raise ValueError("invalid grant")
            tenant, actor, role = grant
            _label(tenant)
            _label(actor)
            if (tenant, actor) in identities:
                raise ValueError("ambiguous identity")
            identities.add((tenant, actor))
            if role not in ("runner", "reviewer"):
                raise ValueError("invalid role")
        if type(team) is not tuple or not 1 <= len(team) <= 8:
            raise ValueError("invalid team")
        for name in team:
            _label(name)
            if name not in skills:
                raise ValueError("unknown specialist")
        for value in (reserve, budget):
            if type(value) is not int or not 1 <= value <= 1_000_000:
                raise ValueError("invalid token limit")
        self._engine = Engine(routes, skills, hooks, context_bytes)
        self._team = team
        self._budget = budget
        self._reserve = reserve
        self._store = Journal(path)
        self._store.bind(
            json.dumps(
                [
                    version,
                    team,
                    [r[0] for r in routes],
                    sorted(skills),
                    len(hooks),
                    context_bytes,
                    budget,
                    reserve,
                    self._grants,
                ],
                sort_keys=True,
            )
        )

    def _grant(self, principal: str, role: str | None = None) -> tuple[str, str]:
        _label(principal)
        grant = self._grants.get(principal)
        if not grant or (role and grant[2] != role):
            raise PermissionError("unauthorized")
        return grant[0], grant[1]

    def _view(self, principal: str, run: _Detail) -> _Detail:
        """Only reviewers can inspect unreleased text, even on idempotent retries."""
        if run["status"] == "completed" or self._grants[principal][2] == "reviewer":
            return run
        return dict(
            run,
            frames=[
                dict(frame, text="Output withheld until approval.")
                for frame in run["frames"]
            ],
        )

    def submit(self, principal: str, goal: str, key: str) -> _Detail:
        """Queue once per tenant, actor and request key."""
        tenant, actor = self._grant(principal, "runner")
        return self._view(
            principal,
            self._store.submit(
                tenant, actor, key, goal, list(self._team), self._budget, self._reserve
            ),
        )

    def step(self, principal: str, uid: str, revision: int) -> _Detail:
        """Claim one specialist. Never reissue work following ambiguous failure."""
        tenant, actor = self._grant(principal, "runner")
        if self._store.get(tenant, uid)["actor"] != actor:
            raise PermissionError("owner required")
        run = self._store.claim(tenant, uid, revision)
        if run["status"] != "running":
            return self._view(principal, run)
        cursor = run["revision"]
        try:
            history = [frame["text"] for frame in run["frames"]]
            result = self._engine.step(
                self._team[len(history)], run["goal"], history, reserve=self._reserve
            )
        except Exception:
            # Plugin exceptions can contain inputs or credentials.
            return self._view(principal, self._store.fail(tenant, uid, cursor))
        return self._view(principal, self._store.finish(tenant, uid, cursor, result))

    def decide(
        self, principal: str, uid: str, revision: int, approved: bool
    ) -> _Detail:
        """Record a terminal decision on an exact revision."""
        tenant, actor = self._grant(principal, "reviewer")
        return self._store.decide(tenant, actor, uid, revision, approved)

    def replay(self, principal: str, uid: str) -> _Detail:
        """Read recorded frames without invoking any agent or tool."""
        return self._view(principal, self._store.get(self._grant(principal)[0], uid))

    def history(self, principal: str) -> list[_Detail]:
        """Return the newest 50 submissions in the principal's tenant."""
        return [
            self._view(principal, run)
            for run in self._store.history(self._grant(principal)[0])
        ]

    def branch(
        self, principal: str, uid: str, key: str, *, goal: str | None = None
    ) -> _Detail:
        """Start a linked, independent run. No prior approval carries over."""
        tenant, actor = self._grant(principal, "runner")
        prior = self._store.get(tenant, uid)
        return self._view(
            principal,
            self._store.submit(
                tenant,
                actor,
                key,
                prior["goal"] if goal is None else goal,
                list(self._team),
                self._budget,
                self._reserve,
                uid,
            ),
        )
