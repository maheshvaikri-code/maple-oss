"""Authenticated loopback client for a Studio endpoint selected by the operator."""

from __future__ import annotations

import argparse
import getpass
import json
import sys
from contextlib import closing
from http.client import HTTPConnection, HTTPException
from typing import Any

from maple._http_contract import decode_object


def request(port: int, token: str, body: dict[str, Any]) -> dict[str, Any]:
    if (
        type(port) is not int
        or not 1 <= port <= 65535
        or not token
        or len(token) > 4096
    ):
        raise ValueError
    raw = json.dumps(body, allow_nan=False).encode()
    if len(raw) > 16384 or not token.isascii() or not token.isprintable():
        raise ValueError
    with closing(HTTPConnection("127.0.0.1", port, timeout=15)) as conn:
        conn.request(
            "POST",
            "/api/ecosystem",
            raw,
            {
                "Origin": f"http://127.0.0.1:{port}",
                "Authorization": "Bearer " + token,
                "Content-Type": "application/json",
            },
        )
        reply = conn.getresponse()
        if reply.status != 200:
            raise SystemExit(f"Refused ({reply.status}). Check state before retrying.")
        return decode_object(reply.read(1048577), max_depth=24)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--port", type=int, required=True, help="Trusted local Studio port"
    )
    parser.add_argument(
        "--op", help="Synthetic command. Supply its fields as a JSON object on stdin."
    )
    parser.add_argument("--revision", type=int)
    parser.add_argument("--component", help="Inspect one catalog ID")
    args = parser.parse_args()
    if (args.op is None) != (args.revision is None) or (args.component and args.op):
        parser.error("Use --component alone or --op with --revision")
    try:
        body: dict[str, Any] = {}
        if args.op is not None:
            raw = sys.stdin.buffer.read(16385)
            if len(raw) > 16384:
                raise ValueError
            body = dict(
                op=args.op,
                revision=args.revision,
                fields=decode_object(raw, max_depth=10),
            )
        # Never fall back to an echoed prompt on a non-interactive terminal.
        import warnings

        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            token = getpass.getpass("Studio key: ")
        data = request(args.port, token, body)
        if args.component is not None:
            data = next(
                row for row in data["components"] if row["id"] == args.component
            )
        print(json.dumps(data, indent=2, allow_nan=False))
    except (
        OSError,
        HTTPException,
        EOFError,
        ValueError,
        KeyError,
        TypeError,
        StopIteration,
        getpass.GetPassWarning,
    ):
        parser.exit(
            1,
            "Unable to confirm Studio request. Check the local port, key and input.\n",
        )


if __name__ == "__main__":
    main()
