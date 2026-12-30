"""Route a synthetic question to the local support handbook."""

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from tools._workspace_routes import _TENANTS, route


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        allow_abbrev=False,
        epilog="Example: --state-dir ./private --tenant red --thread demo 'refund'",
    )
    parser.add_argument(
        "--state-dir",
        type=Path,
        required=True,
        help="Dedicated local directory (0700), initially empty",
    )
    parser.add_argument("--tenant", choices=_TENANTS, required=True)
    parser.add_argument(
        "--thread", required=True, help="1-64 letters, digits, underscores or hyphens"
    )
    parser.add_argument(
        "--fresh", action="store_true", help="Ignore the saved topic for this turn"
    )
    parser.add_argument("question", help="Synthetic question, up to 500 characters")
    args = parser.parse_args()
    try:
        reply = route(
            args.state_dir, args.tenant, args.thread, args.question, fresh=args.fresh
        )
    except BlockingIOError:
        print(
            "Routing state is busy. Wait for the other caller to finish.",
            file=sys.stderr,
        )
        return 3
    except OverflowError:
        print(
            "Thread limit reached. Reuse a thread or start a new lab.", file=sys.stderr
        )
        return 4
    except ValueError:
        print(
            "Check the question, thread and routing snapshot format.", file=sys.stderr
        )
        return 2
    except OSError:
        print("Check the private directory, permissions and handbook.", file=sys.stderr)
        return 1
    print(json.dumps(asdict(reply)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
