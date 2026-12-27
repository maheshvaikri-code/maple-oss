"""Emit disposable browser fixtures for the core interface checks."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from maple.connect.admin_dashboard import render_dashboard
from maple.connect.console_ui import console_html
from maple.connect.resilience import Guard, Limits
from maple.observe.analytics import summarize
from maple.observe.contract import Event
from maple.observe.dashboard import render
from maple.observe.ledger import Ledger
from maple.operations import report


def main() -> None:
    limits = Limits()
    operation = dict(
        operation="calendar.read",
        version="sample",
        revision=4,
        actors=3,
        enabled=True,
        attached=True,
        limits=vars(limits),
        health=dict(Guard(limits).snapshot(), expired=0),
    )
    registry = dict(
        operations=[operation], revision=4, observe_failures=0, audit_failures=0
    )
    with TemporaryDirectory() as directory:
        ledger = Ledger(Path(directory) / "events.db", "sample")
        ledger.append(
            [
                Event(
                    "sample",
                    "server",
                    "one",
                    "trace",
                    1,
                    "model",
                    "ok",
                    "agent",
                    duration_ms=24,
                    model="engine",
                    workflow="flow",
                    score_bp=9989,
                    prompt_tokens=8,
                    completion_tokens=3,
                ),
                Event(
                    "sample",
                    "server",
                    "two",
                    "trace",
                    2,
                    "model",
                    "error",
                    "agent",
                    duration_ms=72,
                    model="engine",
                    workflow="flow",
                ),
            ]
        )
        window = summarize(ledger.read())
    events = [
        dict(
            request_id=key * 32,
            trace_id="b" * 32,
            component=name,
            status=status,
            duration_ms=14,
            timestamp_ms=1000,
        )
        for key, name, status in [("a", "run", 200), ("c", "web", 503)]
    ]
    print(
        json.dumps(
            dict(
                observe=render(window, []),
                empty=render(summarize([]), []),
                operations=report.render(events),
                admin=render_dashboard(registry),
                console=console_html(),
                snapshot=dict(
                    operations=[operation],
                    role="operator",
                    regions=dict(order=["west"]),
                    csrf="sample",
                ),
            )
        )
    )


if __name__ == "__main__":
    main()
