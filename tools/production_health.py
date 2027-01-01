"""Poll one registered deployment. Prints JSON. Exit 0 clear, 1 alert, 2 unknown."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from maple.durable import Database, DurableError
from tools._production_gate import control
from tools._production_health import report
from tools._production_manifest import load


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="python -m tools.production_health --manifest pins.json invoice@r1",
    )
    parser.add_argument(
        "--manifest", required=True, type=Path, help="Private 0600 manifest"
    )
    parser.add_argument("capability", help="Exact graph@version")
    args = parser.parse_args(argv)
    try:
        deployment = load(args.manifest).select(args.capability)
        result = report(control(Database.from_env(), deployment, health=True))
    except (DurableError, OSError, ValueError, TypeError):
        result = {"alerts": ["HEALTH_UNKNOWN"]}
    print(json.dumps(result))
    if "HEALTH_UNKNOWN" in result["alerts"]:
        print(
            "Check manifest, observer grant and authority installation. "
            "See docs/production-health.md.",
            file=sys.stderr,
        )
        return 2
    return int(bool(result["alerts"]))


if __name__ == "__main__":
    raise SystemExit(main())
