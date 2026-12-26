"""Run private PostgreSQL recovery drills from a trusted, full Git checkout."""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
from contextlib import redirect_stdout
from pathlib import Path
from typing import Callable

from . import (
    durable_failover_drill,
    durable_partition_drill,
    durable_restore_drill,
    durable_rolling_drill,
    durable_wire_cut_drill,
)

_ROOT = Path(__file__).resolve().parents[1]
_BUDGET_NS = 60_000_000_000
_STAGES = ("seed", "upgrade", "rollback", "inspect")
_Facts = dict[str, int]


def _upgrade() -> _Facts:
    # Each marker follows successful completion of that stage's assertions.
    # The driver owns shutdown, including on a failed child.
    result = subprocess.run(
        ["bash", "tests/durable/qualify_upgrade.sh"],
        cwd=_ROOT,
        env={"PATH": os.environ["PATH"], "LC_ALL": "C"},
        check=True,
        capture_output=True,
        text=True,
    )
    prefix = "maple.upgrade.v1 "
    stages = tuple(
        line[len(prefix) :]
        for line in result.stdout.splitlines()
        if line.startswith(prefix)
    )
    if stages != _STAGES:
        raise RuntimeError("incomplete upgrade evidence")
    return dict(guarded_upgrade=1, prior_client=1, rollback_verified=1)


# None denotes a measurement. All other values are exact scenario cardinalities.
_EXPECTED: dict[str, dict[str, int | None]] = {
    "restore": dict(recovery_ns=None, acknowledged=2, recovered=2, verified_files=None),
    "failover": dict(
        recovery_ns=None, acknowledged=2, recovered=2, replicas=1, refusals=2
    ),
    "partition": dict(
        recovery_ns=None, acknowledged=1, recovered=1, provider_calls=2, updates=1
    ),
    "wire": dict(precommit_rows=0, recovered=1, conflicts=1),
    "rolling": dict(probes=7, completed=7, overlaps=2, worst_probe_ns=None),
    "upgrade": dict(guarded_upgrade=1, prior_client=1, rollback_verified=1),
}


def _validate(name: str, facts: _Facts) -> None:
    expected = _EXPECTED[name]
    if type(facts) is not dict or facts.keys() != expected.keys():
        raise ValueError("incomplete")
    for key, target in expected.items():
        value = facts[key]
        if type(value) is not int:
            raise ValueError("invalid")
        if target is not None:
            if value != target:
                raise ValueError("mismatch")
        elif value <= 0:
            raise ValueError("invalid")
        elif key.endswith("_ns") and value > _BUDGET_NS:
            raise TimeoutError("recovery budget exceeded")


def _scenarios() -> dict[str, Callable[[], _Facts]]:
    return {
        "restore": durable_restore_drill._qualify,
        "failover": durable_failover_drill._qualify,
        "partition": durable_partition_drill._qualify,
        "wire": durable_wire_cut_drill._qualify,
        "rolling": durable_rolling_drill._qualify,
        "upgrade": _upgrade,
    }


def main() -> int:
    """Emit only verified counters on success or the failing stage and category."""
    scenarios = _scenarios()
    stage = "preflight"
    reason = "invalid_setup"
    checked: dict[str, _Facts] = {}
    try:
        if not __debug__ or tuple(scenarios) != tuple(_EXPECTED):
            raise ValueError
        for stage, run in scenarios.items():
            reason = "drill_failed"
            # Individual drills print private paths. Keep them out of the report.
            with redirect_stdout(io.StringIO()):
                facts = run()
            reason = "invalid_evidence"
            _validate(stage, facts)
            checked[stage] = facts.copy()
    except Exception as error:
        if isinstance(error, TimeoutError):
            reason = "timeout"
        print(
            json.dumps(dict(status="failed", stage=stage, reason=reason)),
            file=sys.stderr,
        )
        return 1
    acknowledged = sum(
        row["acknowledged"] for row in checked.values() if "acknowledged" in row
    )
    lost = sum(
        row["acknowledged"] - row["recovered"]
        for row in checked.values()
        if "acknowledged" in row
    )
    print(
        json.dumps(
            dict(
                profile="maple.recovery/1",
                status="passed",
                budget_ns=_BUDGET_NS,
                acknowledged=acknowledged,
                lost=lost,
                scenarios=checked,
            ),
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
