# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

# MAPLE - Multi Agent Protocol Language Engine.
# Created by: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri).
"""Start a private local Graph Designer session."""

import argparse
import sqlite3
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory

from .server import serve


def main() -> None:
    """Run until interrupted. Only an explicitly named store persists."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=Path, help="SQLite file (default: temporary)")
    parser.add_argument(
        "--port", type=int, default=0, help="Loopback port (default: auto)"
    )
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("Choose a port between 0 and 65535.")
    with ExitStack() as stack:
        try:
            store = args.store
            if store is None:
                store = Path(stack.enter_context(TemporaryDirectory())) / "studio.db"
            server, tokens = serve(store, args.port)
        except (OSError, sqlite3.Error, ValueError):
            parser.error("Cannot start designer. Check the workspace and port.")
        stack.enter_context(server)
        print("Keep these session links private. Press Ctrl+C to stop.")
        if args.store is None:
            print("Temporary workspace. Changes will be lost on exit.")
        for role, token in tokens.items():
            print(
                f"{role}: http://127.0.0.1:{server.server_port}/#token={token}",
                flush=True,
            )
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            return


if __name__ == "__main__":
    main()
