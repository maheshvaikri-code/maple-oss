"""Require synthetic Web trials on a fresh socket-only PostgreSQL cluster."""

from __future__ import annotations

import os
import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from tests.studio_lab import _cluster

WEB = Path(__file__).resolve().parents[1]
MODULES = {
    "delegation",
    "enterprise",
    "gateway",
    "observe_bridge",
    "observe_scores",
    "ops",
    "ops_buffer",
    "ops_hook",
    "ops_identity",
    "ops_incidents",
    "ops_qwen",
    "ops_sender",
    "platform",
    "platform_core",
    "resilience",
    "routing",
}
REQUIRED = {
    ("test_delegation.py", "test_durable_restart_replay_and_conflict"),
    ("test_platform_core.py", "test_isolation_restart_replay_and_both_workflows"),
}
BROWSERS = {
    "inference": ("Chrome passed local model",),
    "observe": ("Observe passed:",),
    "outbox": ("Outbox Chrome passed:",),
    "networks": ("Browser supervisor passed: fixture inference", "Signed desk passed:"),
    "connected": ("Chrome passed: local guide", "disabled model without fallback."),
    "enterprise": ("Enterprise Chrome passed:",),
    "live": ("TLS checks passed:", "Qualified local HTTPS manifest", "Qwen disabled"),
}


def check_report(report: Path, modules: set[str]) -> None:
    # pytest 9 counts successful subtests without emitting individual XML nodes.
    suite = ElementTree.parse(report).find("testsuite")
    if suite is None or any(
        suite.get(k) != "0" for k in ("errors", "failures", "skipped")
    ):
        raise ValueError("Expected Web pytest evidence with no failures or skips")
    passed = {
        (Path(case.attrib["file"]).name, case.attrib["name"])
        for case in suite.findall("testcase")
        if not len(case)
    }
    missing = modules - {file for file, _ in passed}
    if missing or REQUIRED - passed:
        raise ValueError(
            f"Missing Web evidence: {sorted(missing)}, {sorted(REQUIRED - passed)}"
        )


def trial(command: list[str], env: dict[str, str], *markers: str) -> None:
    result = subprocess.run(
        command, cwd=WEB, env=env, timeout=120, text=True, stdout=subprocess.PIPE
    )
    print(result.stdout, end="", flush=True)
    result.check_returncode()
    for marker in markers:
        if marker not in result.stdout:
            raise RuntimeError(f"Missing confirmation from {command}: {marker}")


def main() -> None:
    from platform_core import install

    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("MAPLE_", "TRIAL_", "PG", "PYTEST_"))
    }
    with TemporaryDirectory(dir="/tmp", prefix="web-") as tmp, ExitStack() as stack:
        owner = _cluster(Path(tmp) / "db", stack)
        if not owner.unix_sock:
            raise RuntimeError("Expected disposable database socket")
        db_env = dict(
            env,
            MAPLE_TEST_WEB_PG="1",
            MAPLE_PG_USER=owner.user,
            MAPLE_PG_SOCKET=owner.unix_sock,
            MAPLE_PG_DATABASE=owner.database,
        )
        report = Path(tmp) / "web.xml"
        modules = {f"test_{name}.py" for name in MODULES}
        modules.update(p.name for p in (WEB / "tests").glob("test_*.py"))
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "-q",
                "-o",
                "addopts=",
                "-o",
                "junit_family=xunit1",
                f"--junitxml={report}",
                "tests",
            ],
            cwd=WEB,
            env=db_env,
            check=True,
            timeout=180,
        )
        check_report(report, modules)
        owner.install()
        with owner._transaction() as cur:
            for role in ("alpha", "peer", "beta", "runner"):
                cur.execute(f'CREATE ROLE "{role}" LOGIN')
        install(owner, "north", "alpha", "runner")
        install(owner, "south", "beta", "runner")
        owner.grant("peer", "north", "submitter")
        trial(
            [sys.executable, "tests/platform_trial.py"],
            dict(db_env, MAPLE_PG_USER="alpha", MAPLE_PLATFORM_TRIAL="1"),
            "Chrome passed local agents",
        )

    for name, markers in BROWSERS.items():
        trial(["node", f"tests/{name}.mjs"], env, *markers)
    # Await the exact-page listener in the same process as the extension trial.
    # A busy 4173 must fail before Chromium visits another process's page.
    trial(
        [
            "node",
            "--input-type=module",
            "-e",
            """
        import {start} from './serve.mjs';
        const server = await start(4173);
        try { await import('./tests/extension.mjs'); }
        finally { server.close(); }
        """,
        ],
        env,
        "MV3 passed:",
        "Chrome actions passed:",
    )


if __name__ == "__main__":
    main()
