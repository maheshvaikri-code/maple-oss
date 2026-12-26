"""Private, pinned, metadata-only discovery."""

from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from maple.connect import (
    ConnectError,
    ConnectorCatalog,
    ConnectorRelease,
    DistributedConnectorManager,
    Operation,
    SQLiteControlStore,
    business_reader,
)

OP = Operation(
    "lab.read",
    "Synthetic",
    ("resource",),
    lambda args, key: {"healthy": True},
    False,
    "private.alias",
)


@pytest.mark.parametrize(
    "version", ["latest", "0.1", "01.2.3", "1.2.3\n", "1.0.-1", None]
)
def test_release_validation(version: Any) -> None:
    with pytest.raises(ConnectError, match="invalid"):
        ConnectorRelease(OP, version, "lab", True)


def test_catalog_trust() -> None:
    with pytest.raises(ConnectError, match="invalid"):
        ConnectorRelease(OP, "1.0.0", "lab")
    stripe = business_reader("stripe", {"sample": ("prod_1",)})
    with pytest.raises(ConnectError, match="invalid"):
        ConnectorRelease(replace(stripe, approval=False), "1.0.0", "lab", True)
    release = ConnectorRelease(stripe, "1.0.0", "lab")
    assert release.manifest()["compatibility"] == "compatible"
    for duplicate in (
        release,
        replace(release, version="1.0.1"),
        replace(release, deployment="other"),
    ):
        with pytest.raises(ConnectError, match="conflict"):
            ConnectorCatalog([release, duplicate])


def test_pinned_install(tmp_path: Path) -> None:
    store = SQLiteControlStore(tmp_path / "store")
    store.initialize()

    def worker() -> DistributedConnectorManager:
        return DistributedConnectorManager(
            "tenant", store, audit=lambda *a: None, resolve=lambda *a: "fixture"
        )

    a, b = worker(), worker()
    catalog = ConnectorCatalog(
        [ConnectorRelease(OP, v, "lab-" + v, True) for v in ("1.10.1", "1.2.0")]
    )
    items = catalog.search("LAB")
    assert [i["version"] for i in items] == ["1.2.0", "1.10.1"]
    assert "private.alias" not in repr(items) and "handler" not in repr(items)
    items[0]["fields"].clear()
    assert catalog.search()[0]["fields"] == ["resource"]
    with pytest.raises(ConnectError, match="invalid"):
        catalog.install(a, OP.name, "latest", {})
    v = catalog.install(a, OP.name, "1.2.0", {"reader": {"resource": ["item"]}})
    with pytest.raises(ConnectError, match="conflict"):
        catalog.attach(b, OP.name, "1.10.1")
    assert catalog.attach(b, OP.name, "1.2.0") == v
    assert b.call("reader", OP.name, {"resource": "item"}) == {"healthy": True}
    assert b.search("other") == []
