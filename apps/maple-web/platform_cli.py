"""Run a single-principal portal or a separately authorized Core worker."""

import argparse
import signal
from pathlib import Path

import platform_core
from gateway import platform_server
from pilot import pairing
from web_sessions import Sessions

from maple.durable import Database, DurableClient


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    portal = commands.add_parser("serve")
    portal.add_argument("--realm", required=True)
    portal.add_argument("--workspace", required=True)
    portal.add_argument("--role", choices=["reader", "submitter"], required=True)
    portal.add_argument("--pair-file", type=Path, required=True)
    portal.add_argument("--port", type=int, default=4175)
    job = commands.add_parser("worker")
    job.add_argument("--workspace", required=True)
    job.add_argument("--agent-id", required=True)
    job.add_argument("--kind", choices=["summary", "compare"], required=True)
    args = parser.parse_args()
    db = Database.from_env()
    if args.command == "worker":
        print(
            "Processed"
            if platform_core.process(db, args.workspace, args.agent_id, args.kind)
            else "Idle"
        )
        return
    sessions = Sessions(args.realm)
    token = sessions.issue(DurableClient(db, args.workspace), args.role)
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    with platform_server(sessions, port=args.port) as server, pairing(
        args.pair_file, token
    ):
        print(f"http://127.0.0.1:{server.server_port}/", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
