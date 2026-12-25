"""Run a local gateway or process one queued comparison as a separate principal."""

import argparse
import os
import secrets
import signal
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from delegation import worker
from gateway import create_server
from maple_bot.engine import Bot
from routing import Router

from maple.durable import Database, DurableClient


@contextmanager
def pairing(path: Path, token: str) -> Iterator[None]:
    parent = path.parent.stat()
    if parent.st_uid != os.geteuid() or parent.st_mode & 0o077:
        raise PermissionError("Use a private owner-only directory")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    created = os.fstat(fd)
    try:
        with os.fdopen(fd, "w") as stream:
            stream.write(token + "\n")
        yield
    finally:
        try:
            if os.path.samestat(path.lstat(), created):
                path.unlink()
        except FileNotFoundError:
            pass


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve")
    serve.add_argument("--port", type=int, default=4174)
    serve.add_argument("--pair-file", type=Path, required=True)
    serve.add_argument("--documents", type=Path, nargs="+", default=[])
    serve.add_argument("--ollama", action="store_true")
    serve.add_argument("--workspace")
    job = commands.add_parser("worker")
    job.add_argument("--workspace", required=True)
    job.add_argument("--agent-id", required=True)
    args = parser.parse_args()
    if args.command == "worker":
        with worker(Database.from_env(), args.workspace, args.agent_id) as agent:
            print("Processed" if agent.run_once() else "Idle")
        return
    client = (
        DurableClient(Database.from_env(), args.workspace) if args.workspace else None
    )
    dispatch = Router(Bot.load(args.documents), args.ollama, client)
    token = secrets.token_hex(32)
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    with create_server(token, port=args.port, dispatch=dispatch) as server, pairing(
        args.pair_file, token
    ):
        print(f"http://127.0.0.1:{server.server_port}/", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
