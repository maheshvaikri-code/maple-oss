"""Private PostgreSQL scheduler for bounded, pure MAPLE agent work."""

from __future__ import annotations

import argparse
import json
import secrets
import sys
from contextlib import ExitStack, nullcontext
from pathlib import Path

from maple import Agent, Config
from maple._http_contract import decode_object
from maple.core.message import Message
from maple.durable import Database, DurableError
from tools._studio_pg_scheduler import PgLedger
from tools._studio_placement import initial
from tools._studio_workers import Bound, workers
from tools.studio_orchestration import _LIMIT, _Executor, _local, supervise


def run_agents(
    ledger: PgLedger,
    policy: dict,
    jobs: list[dict],
    execute: _Executor = _local,
    *,
    standby: bool = False,
) -> dict[str, int]:
    """One private MAPLE agent per admitted host, bound to a trusted executor."""
    initial(policy, jobs)
    if any(h["slots"] != 1 for h in policy["hosts"].values()):
        raise ValueError("Use one single-flight agent per worker channel")
    broker = "memory://scheduler-" + secrets.token_hex(16)
    with ExitStack() as stack:

        def start(name: str) -> Agent:
            agent = Agent(Config(agent_id=name, broker_url=broker))
            stack.callback(agent.stop)
            return agent

        sender = start("controller")

        # Correlation is handled by request's temporary subscription.
        @sender.handler("VERIFIED")
        def received(message: Message) -> None:
            return None

        agents = {}

        def register(host: str) -> None:
            agent = start("slot-" + host)

            @agent.handler("SCHEDULE")
            def handle(message: Message) -> Message:
                task = message.payload
                try:
                    ok = execute(host, task["skill"], task["value"]) is True
                except OSError:
                    ok = False
                return Message("VERIFIED", payload={"ok": ok})

            agent.start()
            agents[host] = agent

        for host in policy["hosts"]:
            register(host)
        sender.start()

        def dispatch(host: str, skill: str, value: int) -> bool:
            request = Message(
                "SCHEDULE",
                receiver=agents[host].agent_id,
                payload=dict(skill=skill, value=value),
            )
            response = sender.request(request, timeout="5s")
            if response.is_err():
                return False
            reply = response.unwrap()
            return (
                reply.message_type == "VERIFIED"
                and reply.sender == agents[host].agent_id
                and reply.payload.get("ok") is True
            )

        return supervise(ledger, policy, jobs, list(agents), dispatch, standby=standby)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run a private MAPLE scheduler against a dedicated MAPLE_PG database.",
        allow_abbrev=False,
    )
    parser.add_argument("action", choices=("install", "status", "run", "standby"))
    parser.add_argument("--tenant", required=True)
    parser.add_argument("--workspace", required=True)
    parser.add_argument(
        "--workers",
        type=Path,
        help="Absolute private directory of approved pinned workers",
    )
    args = parser.parse_args()
    if args.workers and args.action not in ("run", "standby"):
        parser.error("Worker channels require run or standby")
    try:
        ledger = PgLedger(Database.from_env(), args.tenant, args.workspace)
        if args.action == "install":
            ledger.install()
        if args.action in ("install", "status"):
            print(json.dumps(ledger.report(), sort_keys=True))
            return 0
        raw = sys.stdin.buffer.read(_LIMIT + 1)
        if len(raw) > _LIMIT:
            raise ValueError
        body = decode_object(raw, max_depth=5)
        if body.keys() != {"policy", "jobs"}:
            raise ValueError
        policy = body["policy"]
        initial(policy, body["jobs"])
        if set(policy["quotas"]) != {args.tenant}:
            raise ValueError
        with (
            workers(args.workers, list(policy["hosts"]))
            if args.workers
            else nullcontext(_local)
        ) as execute:
            binding = execute.binding if isinstance(execute, Bound) else "local"
            report = run_agents(
                ledger.for_execution(binding),
                policy,
                body["jobs"],
                execute,
                standby=args.action == "standby",
            )
        print(json.dumps(report, sort_keys=True))
        return int(bool(report["queued"] or report["failed"]))
    except (ValueError, OSError, RuntimeError, DurableError):
        print(
            "Check the batch, scope, database and current lease before retrying.",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
