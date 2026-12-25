"""Offline administration report boundaries."""

from base64 import b64encode
from hashlib import sha256
from re import DOTALL, findall
from typing import Any, Dict

import pytest

from maple.connect.admin_dashboard import render_dashboard
from maple.connect.contract import ConnectError
from maple.connect.resilience import Guard, Limits


def report() -> Dict[str, Any]:
    limits = Limits()
    return dict(
        revision=5,
        observe_failures=2,
        audit_failures=0,
        operations=[
            dict(
                operation="calendar.read",
                revision=4,
                actors=3,
                enabled=True,
                attached=False,
                limits=vars(limits).copy(),
                health=dict(Guard(limits).snapshot(), expired=7),
            )
        ],
    )


@pytest.mark.parametrize(
    "key", ["actors", "enabled", "attached", "revision", "limits", "health"]
)
def test_reject_untrusted_fields(key: str) -> None:
    data = report()
    data["operations"][0][key] = ["sensitive"]
    with pytest.raises(ConnectError, match="^invalid$"):
        render_dashboard(data)


@pytest.mark.parametrize(
    "key", ["condition", "state", "retry_after", "expired", "successes"]
)
def test_reject_untrusted_health(key: str) -> None:
    data = report()
    data["operations"][0]["health"][key] = "<script>"
    with pytest.raises(ConnectError, match="^invalid$"):
        render_dashboard(data)


def test_render_allowlist_and_csp() -> None:
    data = report()
    row = data["operations"][0]
    for obj in (data, row, row["health"], row["limits"]):
        obj.update(
            tenant="sensitive",
            credentials="sensitive",
            grants=["sensitive"],
        )
    row["operation"] = '</summary><img src=x>&"'
    html = render_dashboard(data)
    assert "sensitive" not in html
    assert "&lt;/summary&gt;&lt;img src=x&gt;&amp;&quot;" in html
    assert "<img" not in html and "innerHTML" not in html
    assert "default-src 'none'" in html and "unsafe-inline" not in html
    for tag in ("style", "script"):
        (source,) = findall(f"<{tag}>(.*?)</{tag}>", html, flags=DOTALL)
        digest = b64encode(sha256(source.encode()).digest()).decode()
        assert f"{tag}-src 'sha256-{digest}'" in html
    assert html == render_dashboard(data)


def test_render_snapshot_and_empty() -> None:
    data = report()
    html = render_dashboard(data)
    for value in (
        "calendar.read",
        "Detached",
        "Enabled",
        "Unknown",
        "Expired leases",
        "No matches",
        "Print",
        "Search operations",
    ):
        assert value in html
    data["operations"] = []
    empty = render_dashboard(data)
    assert "No operations registered" in empty
    assert "<details" not in empty


@pytest.mark.parametrize("invalid", [None, -1, True, 1.5])
def test_invalid_revision(invalid: object) -> None:
    data = report()
    data["revision"] = invalid
    with pytest.raises(ConnectError, match="^invalid$"):
        render_dashboard(data)
