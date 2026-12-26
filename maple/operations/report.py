# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Read-only incident summaries over a private recorder snapshot."""

from __future__ import annotations

import re
from collections import Counter
from fractions import Fraction
from html import escape

from .telemetry import validate_event


def _summary(count: int, failed: int, allowance: Fraction) -> dict:
    remaining = int(count * allowance) - failed
    if count == failed:
        level = "SEV1"
        action = "Page on-call now. Confirm outage. Update every 15 minutes."
    elif remaining < 0:
        level = "SEV2"
        action = "Pause releases. Engage the owner within 30 minutes."
    elif failed:
        level = "SEV3"
        action = "Open a ticket within one business day. Review failures."
    else:
        level = "OK"
        action = "Continue monitoring."
    return dict(
        requests=count,
        failures=failed,
        availability=(count - failed) / count,
        budget_remaining=remaining,
        severity=level,
        escalation=action,
    )


def report(
    events: list[dict], target: float = 0.99, request_id: str | None = None
) -> dict:
    """Compute snapshot SLOs. Exact request lookup filters only event details.

    HTTP 429 and 5xx spend one unit each. Negative remaining units indicate
    excess failures. An empty component map indicates no observations.
    """
    if type(target) not in (int, float) or not 0 < target <= 1:
        raise ValueError("target must be in (0, 1]")
    if request_id is not None and (
        type(request_id) is not str
        or not re.fullmatch("[0-9a-f]{32}", request_id)
        or request_id == "0" * 32
    ):
        raise ValueError("invalid request ID")
    counts: Counter[str] = Counter()
    failures: Counter[str] = Counter()
    matches = []
    for raw in events:
        event = validate_event(raw)
        name = event["component"]
        counts[name] += 1
        if event["status"] == 429 or event["status"] >= 500:
            failures[name] += 1
        if request_id is None or request_id == event["request_id"]:
            matches.append(event)
    # Preserve whole-request thresholds such as 9/10 at a 0.9 target.
    allowance = 1 - Fraction(str(target))
    components = {
        name: _summary(counts[name], failures[name], allowance)
        for name in sorted(counts)
    }
    return dict(
        target=target,
        total=sum(counts.values()),
        components=components,
        events=matches,
    )


_HEADER = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy"
 content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'">
<title>MAPLE incident report</title>
<style>
body{margin:0;background:#f3f6f8;color:#152e40;font:1rem/1.55 system-ui}
main{max-width:76rem;margin:auto;padding:clamp(1rem,4vw,3rem)}
h1,h2{line-height:1.2;margin:.5em 0}
header{border-top:5px solid #006855;padding-top:1rem}
header strong{color:#006855;letter-spacing:.09em}
section{margin-top:2rem}p code{overflow-wrap:anywhere}
div{overflow:auto;background:white;border:1px solid #b6c8d1}
div:focus{outline:3px solid #065bbc;outline-offset:3px}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
th,td{text-align:left;padding:.75rem;border-bottom:1px solid #dbe4ea}
thead{background:#15384b;color:white}
tbody tr:nth-child(even){background:#edf4f7}
.SEV1,.SEV2{color:#942222}.SEV3{color:#754400}.OK{color:#006048}
</style></head><body><main><header>
<strong>MAPLE / PRIVATE SNAPSHOT</strong><h1>Incident report</h1></header>"""


def _table(title: str, headings: str, rows: list[str]) -> str:
    columns = "".join(f'<th scope="col">{h}</th>' for h in headings.split("|"))
    return (
        f'<div role="region" aria-label="{title}" tabindex="0">'
        f'<table aria-label="{title}"><thead><tr>{columns}</tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div>'
    )


def render(
    events: list[dict], target: float = 0.99, request_id: str | None = None
) -> str:
    """Return a standalone HTML snapshot. Keep generated files private."""
    data = report(events, target, request_id)
    parts = [
        _HEADER,
        f"<p>{data['total']} requests &middot; "
        f"Availability target {target*100:.12g}%</p>",
    ]
    if not data["total"]:
        return "".join(parts) + (
            "<p>No data. Check the recorder before assessing availability.</p>"
            "</main></body></html>"
        )
    parts.append(
        "<section><h2>Service objectives</h2>"
        "<p>HTTP 429 and 5xx count as failures. A negative budget shows "
        "how many failures exceeded the allowance.</p>"
    )
    rows = [
        f'<tr><th scope="row">{escape(name)}</th>'
        f'<td class="{s["severity"]}"><b>{s["severity"]}</b></td>'
        f'<td>{s["requests"]}</td><td>{s["failures"]}</td>'
        f'<td>{s["availability"]:.3%}</td><td>{s["budget_remaining"]}</td>'
        f'<td>{escape(s["escalation"])}</td></tr>'
        for name, s in data["components"].items()
    ]
    parts.append(
        _table(
            "Service objectives",
            "Component|Severity|Requests|Failures|Availability|Budget|Next",
            rows,
        )
    )
    parts.append("</section><section><h2>Request history</h2>")
    if request_id:
        parts.append(
            f"<p>Showing request <code>{escape(request_id)}</code> "
            "only. Service totals cover the full snapshot.</p>"
        )
    if data["events"]:
        rows = [
            f'<tr><th scope="row">{escape(e["component"])}</th>'
            f'<td>{e["status"]}</td><td>{e["timestamp_ms"]}</td>'
            f'<td>{e["duration_ms"]}</td>'
            f'<td><code>{escape(e["request_id"])}</code></td>'
            f'<td><code>{escape(e["trace_id"])}</code></td></tr>'
            for e in reversed(data["events"])
        ]
        parts.append(
            _table(
                "Request history",
                "Component|HTTP|Epoch (ms)|Duration (ms)|Request ID|Trace ID",
                rows,
            )
        )
    else:
        parts.append("<p>No matching requests in this snapshot.</p>")
    return "".join(parts) + "</section></main></body></html>"
