"""Check the committed-event projection independently of optional PostgreSQL."""

from typing import Any

import pytest

from tools._workspace_team import summary


def event(seq: int, **override: Any) -> dict[str, Any]:
    return (
        dict(
            seq=seq,
            actor="alice",
            action="turn",
            revision=seq,
            at=100,
            trace="a" * 32,
            latencyMs=81,
            promptTokens=10,
            completionTokens=2,
            costNusd=2800,
            model=True,
        )
        | override
    )


def test_window() -> None:
    assert summary("red", []) == dict(
        count=0, p95Ms=None, promptTokens=None, completionTokens=None, costNusd=None
    )
    updates = [
        event(
            2,
            action="submit",
            model=False,
            latencyMs=0,
            promptTokens=None,
            completionTokens=None,
            costNusd=None,
        ),
        event(1),
    ]
    assert summary("red", updates) == dict(
        count=2, p95Ms=81, promptTokens=10, completionTokens=2, costNusd=2800
    )
    updates.insert(0, event(3, costNusd=None, latencyMs=300))
    assert summary("red", updates) == dict(
        count=3, p95Ms=300, promptTokens=20, completionTokens=4, costNusd=None
    )
    updates.insert(0, event(4, promptTokens=None, completionTokens=None, costNusd=None))
    assert summary("red", updates) == dict(
        count=4, p95Ms=300, promptTokens=None, completionTokens=None, costNusd=None
    )
    assert summary("red", [event(1, costNusd=0)])["costNusd"] == 0


@pytest.mark.parametrize(
    "args",
    [
        ["--init-team"],
        ["--qwen"],
        ["--team", "--store", "."],
        ["--team", "--rates", "1", "2"],
        ["--team", "--qwen", "--rates", "-1", "2"],
    ],
)
def test_incompatible_flags(monkeypatch: pytest.MonkeyPatch, args: list[str]) -> None:
    from tools.workspace import main

    monkeypatch.setattr("sys.argv", ["workspace", *args])
    with pytest.raises(SystemExit) as failure:
        main()
    assert failure.value.code == 2
