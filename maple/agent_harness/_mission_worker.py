# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Standalone, stdlib-only quote analyst. One bounded job on stdin, no tools."""

from __future__ import annotations

import json
import sys
from typing import Optional

QUOTES = {"Atlas": (1050, 5), "Beacon": (850, 9), "Cedar": (1150, 3)}


def analyze(
    name: str, dataset: str, cost: int, days: int, quote: Optional[list[int]] = None
) -> str:
    if dataset == "custom":
        if quote is None or len(quote) != 2 or any(type(v) is not int for v in quote):
            raise ValueError("Invalid synthetic quote")
        price, lead = quote
    else:
        price, lead = QUOTES[name]
    if dataset == "missing_quote" and name == "Beacon":
        return "missing"
    if dataset not in ("standard", "missing_quote", "custom"):
        raise ValueError("Unknown catalog")
    reasons = []
    if price > cost:
        reasons.append("over budget")
    if lead > days:
        reasons.append("late")
    return f"{name} | USD {price} | {lead} days | {', '.join(reasons) or 'eligible'}"


def respond(envelope: dict) -> dict:
    header = envelope["header"]
    name = header["receiver"]
    if header["sender"] != "supervisor" or header["messageType"] != "CHECK_QUOTE":
        raise ValueError("Invalid assignment")
    return {
        "sender": name,
        "receiver": "supervisor",
        "correlationId": header["messageId"],
        "result": analyze(name, **envelope["payload"]),
    }


if __name__ == "__main__":
    sys.stdout.write(json.dumps(respond(json.loads(sys.stdin.buffer.read(1024)))))
