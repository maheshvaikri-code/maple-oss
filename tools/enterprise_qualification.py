"""Repeat the synthetic acceptance suite with no external inputs."""

import json
import sys

from tools._qualification_batches import run


def main() -> int:
    if len(sys.argv) != 1:
        print("Usage: python -m tools.enterprise_qualification", file=sys.stderr)
        return 2
    report = run()
    print(json.dumps(report, sort_keys=True, indent=2, allow_nan=False))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
