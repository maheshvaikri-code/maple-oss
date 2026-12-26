# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Trusted operator policy drafts and redacted checks against a separate baseline."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from time import time
from typing import TYPE_CHECKING

from ._managed_policy import Grant, Rule, _validate
from .access_token import is_identifier

if TYPE_CHECKING:
    from ._authority import PolicyAuthority

_MAX_BYTES = 1024**2


@dataclass(frozen=True)
class Snapshot:
    """A published policy or a draft at its positive base version."""

    tenant: str
    version: int
    grants: tuple[Grant, ...]
    rules: tuple[Rule, ...]

    def __post_init__(self) -> None:
        if not is_identifier(self.tenant):
            raise ValueError("Expected a tenant identifier")
        _validate(self.version, self.grants, self.rules)


def _unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate policy field")
    return result


def load(path: Path) -> Snapshot:
    """Read at most 1 MiB of UTF-8 JSON. Reject ambiguous or malformed drafts."""
    with path.open("rb") as stream:
        data = stream.read(_MAX_BYTES + 1)
    if len(data) > _MAX_BYTES:
        raise ValueError("Policy exceeds 1 MiB")
    try:
        raw = json.loads(data.decode("utf-8"), object_pairs_hook=_unique_fields)
        if (
            not isinstance(raw, dict)
            or not isinstance(raw["grants"], list)
            or not isinstance(raw["rules"], list)
        ):
            raise ValueError("Expected policy with grant and rule arrays")
        for rule in raw["rules"]:
            if not isinstance(rule["path"], list):
                raise ValueError("Expected a path array")
            rule["path"] = tuple(rule["path"])
        raw["rules"] = tuple(Rule(**item) for item in raw["rules"])
        raw["grants"] = tuple(Grant(**item) for item in raw["grants"])
        snapshot = Snapshot(**raw)
    except (TypeError, KeyError, RecursionError) as exc:
        raise ValueError("Invalid policy snapshot fields") from exc
    if len(set(snapshot.grants)) != len(snapshot.grants) or len(
        set(snapshot.rules)
    ) != len(snapshot.rules):
        raise ValueError("Duplicate policy entry")
    return snapshot


def _record(entry: Grant | Rule) -> dict[str, object]:
    record = asdict(entry)
    if isinstance(entry, Rule):
        record["path"] = list(entry.path)
    return record


def _changes(
    name: str, old: tuple[Grant | Rule, ...], new: tuple[Grant | Rule, ...]
) -> dict[str, object]:
    previous = Counter(old)
    proposed = Counter(new)
    return {
        name + "_added": [_record(item) for item in (proposed - previous).elements()],
        name + "_removed": [_record(item) for item in (previous - proposed).elements()],
        name + "_reordered": [item for item in old if item in proposed]
        != [item for item in new if item in previous],
    }


def compare(before: Snapshot, after: Snapshot) -> dict[str, object]:
    """Show sensitive additions and removals only to trusted operators."""
    if before.tenant != after.tenant:
        raise ValueError("Cannot compare across tenants")
    return {
        "before_version": before.version,
        "after_version": after.version,
        **_changes("grants", before.grants, after.grants),
        **_changes("rules", before.rules, after.rules),
    }


def offboard(snapshot: Snapshot, subject: str) -> Snapshot:
    """Draft removal of all grants for one exact subject at the same version."""
    if not is_identifier(subject):
        raise ValueError("Expected a subject identifier")
    return replace(
        snapshot, grants=tuple(g for g in snapshot.grants if g.subject != subject)
    )


def dashboard(authority: PolicyAuthority, expected: Snapshot) -> dict[str, object]:
    """Read live policy and retained node counts separately. Propagate outages."""
    if authority.tenant != expected.tenant:
        raise ValueError("Expected baseline for the authority tenant")
    current = Snapshot(authority.tenant, *authority.current())
    now = time()
    return {
        "version": current.version,
        "drift": current != expected,
        "expired_grants": sum(grant.expires_at <= now for grant in current.grants),
        "nodes": authority.report(),
    }
