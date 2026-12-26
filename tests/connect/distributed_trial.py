"""Create a synthetic dashboard from two workers. No network or provider access."""

import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from maple.connect import (
    ConnectError,
    DistributedConnectorManager,
    Limits,
    Operation,
    SQLiteAudit,
    SQLiteControlStore,
    connector_inventory,
    render_dashboard,
)


def trial(folder: Path) -> str:
    store = SQLiteControlStore(folder / "authority.db")
    store.initialize()

    def worker(name: str) -> DistributedConnectorManager:
        return DistributedConnectorManager(
            "demo",
            SQLiteControlStore(folder / "authority.db"),
            audit=SQLiteAudit(folder / (name + ".db")),
            approve=lambda *a: True,
            resolve=lambda *a: "fixture",
        )

    admin = worker("admin")
    peer = worker("peer")
    access = {"reader": {"resource": ["sample"]}}

    def read(*args: Any) -> bool:
        return True

    def unavailable(*args: Any) -> None:
        raise RuntimeError

    names = ["adyen.read", "brevo.read", "campaignmonitor.read", "stripe.read"]
    for row in connector_inventory():
        name = row["operation"]
        if name not in names:
            continue
        failing = name in names[1:3]
        op = Operation(
            name,
            "Synthetic lookup",
            ("resource",),
            unavailable if failing else read,
            credential="demo",
        )
        version = admin.install(
            op,
            access,
            deployment="fixture",
            limits=Limits(failures=1 if name == names[1] else 3, cooldown=180),
        )
        if name != names[2]:
            peer.attach(op, deployment="fixture")
        try:
            assert (
                admin.call("reader", name, {"resource": "sample"}) is True
                and not failing
            )
        except ConnectError as exc:
            assert failing and exc.code == "failed"
        if name == names[3]:
            reg = peer.registry("reader")
            admin.set_enabled(name, False, expected=version)
            assert reg.execute(name, {"resource": "sample"}).is_err()
    report = peer.report()
    assert [item["operation"] for item in report["operations"]] == names
    assert [item["health"]["condition"] for item in report["operations"]] == [
        "healthy",
        "unavailable",
        "degraded",
        "healthy",
    ]
    return render_dashboard(report)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Use Python without -O and provide one new HTML path")
    with TemporaryDirectory() as folder:
        html = trial(Path(folder))
    with os.fdopen(
        os.open(sys.argv[1], os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600),
        "w",
        encoding="utf-8",
    ) as output:
        output.write(html)
    print("2 workers, 4 synthetic operations, stale registry refused")
