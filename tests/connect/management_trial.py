"""Run a local synthetic managed workload on POSIX with Python assertions enabled."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Dict, Optional
from unittest.mock import Mock

from maple.connect import (
    ConnectError,
    ConnectorManager,
    CredentialStore,
    Limits,
    OAuthToken,
    ObserveSink,
    Operation,
    SQLiteAudit,
)
from maple.observe import Ledger


def run_trial(root: Path) -> None:
    audit = SQLiteAudit(root / "audit")
    ledger = Ledger(root / "events", "lab")
    store = CredentialStore(clock=lambda: 100)
    renew = Mock(return_value=OAuthToken("fresh-token", "rotated", 1000))
    store.oauth("lab", "auth", OAuthToken("stale-token", "first", 101), renew)

    def handler(args: Dict[str, str], secret: Optional[str]) -> Dict[str, bool]:
        assert args == {"resource": "item"} and secret == "fresh-token"
        return {"ok": True}

    op = Operation(
        "example.read", "Synthetic", ("resource",), handler, credential="auth"
    )
    manager = ConnectorManager(
        "lab",
        audit=audit,
        resolve=store,
        approve=lambda *_: True,
        observe=ObserveSink(ledger),
    )
    manager.install(
        op,
        {"agent": {"resource": ["item"]}},
        allow_custom=True,
        limits=Limits(calls=100, window=600, concurrency=16),
    )

    def run(i: int) -> str:
        try:
            result = manager.call(
                "agent", op.name, {"resource": "item" if i % 4 else "denied"}
            )
            assert result == {"ok": True}
            return "success"
        except ConnectError as exc:
            return exc.code

    with ThreadPoolExecutor(16) as pool:
        outcomes = Counter(pool.map(run, range(200)))
    print(dict(sorted(outcomes.items())))
    records = audit.recent("lab", 500)
    events = ledger.read()
    assert outcomes == {"denied": 50, "success": 100, "rate_limited": 50}
    renew.assert_called_once_with("lab", "auth", "first")
    assert len(events) == 200 and len(records) == 400
    assert Counter(r["request_id"] for r in records) == Counter(
        {e.trace_id: 2 for e in events}
    )
    assert len(set(e.trace_id for e in events)) == 200
    report = manager.report()
    assert report["operations"][0]["health"]["successes"] == 100
    assert not report["observe_failures"] and not report["audit_failures"]
    print(
        "16 threads, 200 calls, 1 renewal, 100 successes, 400 audit rows, 200 correlated Observe events"
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable Python assertions")
    with TemporaryDirectory() as directory:
        run_trial(Path(directory))
