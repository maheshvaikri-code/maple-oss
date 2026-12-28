"""Exercise installed MAPLE under a read-only, unprivileged container profile."""

import json
import os
import sys
from importlib.metadata import version
from pathlib import Path
from typing import Any

import maple
from maple.autonomy.graph import GraphDefinition
from maple.cli import doctor_report

_REQUIRED = {
    "core",
    "evaluation",
    "events",
    "execution",
    "interop",
    "retrieval",
    "server",
    "sessions",
}


def verify(doctor: dict[str, Any], expected_version: str) -> None:
    checks = doctor.get("checks")
    if (
        doctor.keys() != {"checks", "version", "network", "ready", "status"}
        or doctor["version"] != expected_version
        or doctor["status"] != "SUCCESS"
        or doctor["network"] is not False
        or doctor["ready"] is not True
        or type(checks) is not dict
        or checks.keys() != _REQUIRED
        or not all(value is True for value in checks.values())
    ):
        raise RuntimeError("installed runtime check failed")


def main() -> None:
    if (
        os.geteuid() != 65532
        or os.getegid() != 65532
        or not os.statvfs("/").f_flag & os.ST_RDONLY
        or Path("/var/run/secrets/kubernetes.io/serviceaccount").exists()
    ):
        raise RuntimeError("unexpected container privileges")
    if not Path(maple.__file__).resolve().is_relative_to(Path(sys.prefix).resolve()):
        raise RuntimeError("MAPLE imported outside environment")
    doctor = doctor_report()
    verify(doctor, version("maple-oss"))
    graph = GraphDefinition(
        json.dumps(
            dict(
                version=1,
                name="installed",
                inputs=[],
                state={},
                entry="start",
                nodes={"start": {"next": "finish"}, "finish": {"next": "__end__"}},
            )
        )
    )
    run = (
        graph.compile({"start": lambda ctx: {}, "finish": lambda ctx: {}})
        .run({})
        .unwrap()
    )
    if run.status != "completed" or run.completed_nodes != ["start", "finish"]:
        raise RuntimeError("installed graph failed")
    print(json.dumps(dict(doctor=doctor, steps=run.completed_nodes), sort_keys=True))


if __name__ == "__main__":
    main()
