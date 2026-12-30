"""Serve one fixed handbook graph node in a private worker process."""

from __future__ import annotations

import argparse
import json
import select
import sys
from contextlib import ExitStack
from uuid import uuid4

from maple.durable import Database, DurableError
from tools._workspace_answer import MODELS
from tools._workspace_engine import worker
from tools._workspace_nodes import handlers
from tools._workspace_runtime import configure
from tools._workspace_team import TENANTS


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("node", choices=("router", "researcher", "evaluator"))
    parser.add_argument("--qwen", choices=MODELS)
    args = parser.parse_args()
    try:
        db = Database.from_env()
        configure(db, args.qwen)
        with ExitStack() as stack:
            workers = []
            for tenant in TENANTS:
                handler = handlers(tenant, args.qwen)[args.node]
                agent = worker(
                    db,
                    tenant,
                    args.qwen,
                    args.node,
                    f"{args.node}-{uuid4().hex}",
                    handler,
                )
                workers.append(stack.enter_context(agent))
            print(json.dumps(dict(node=args.node)), flush=True)
            while not select.select([sys.stdin], [], [], 0.12)[0]:
                for agent in workers:
                    agent.run_once()
    except KeyboardInterrupt:
        pass
    except (ValueError, OSError, DurableError):
        raise SystemExit(
            "Worker stopped. Check local runtime and model policy."
        ) from None


if __name__ == "__main__":
    main()
