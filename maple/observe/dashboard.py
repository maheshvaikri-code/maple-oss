# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Offline HTML snapshot of a single Observe window."""

from __future__ import annotations

from base64 import b64encode
from hashlib import sha256
from html import escape
from typing import Any, Dict, List, Optional, Sequence

from maple._report_style import LOGO as _LOGO
from maple._report_style import THEME as _THEME

__all__ = ["render"]

_LIMIT = 20
_CSS = _THEME + """
body{overflow-wrap:anywhere}
main,header div{width:min(94%,1180px);margin:auto;padding:1.25rem 0}
header div,.row{display:flex;align-items:center;justify-content:space-between;
gap:1rem;flex-wrap:wrap}
h1,h2,p,dl,dd{margin:0}
h1{font-size:1.4rem;letter-spacing:-.035em}
header h1{display:flex;align-items:center;gap:8px}
h2,summary{font-weight:650;font-size:1.1rem}
p,dt,th,small{color:var(--quiet);font-size:.9rem}
article,details,aside{background:var(--surface);border:1px solid var(--line);
border-radius:8px;padding:1.25rem}
aside{background:#fff3ed;border-color:#f7b39c;color:#862d12;margin-bottom:1rem}
.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:1rem;
margin:1rem 0}
.pair{grid-template-columns:repeat(2,minmax(0,1fr))}
.grid:not(.pair){gap:1px;background:var(--line);border:1px solid var(--line);
border-radius:8px;overflow:hidden}
.grid:not(.pair) article{border:none;border-radius:0}
dt{font-weight:600}
dd{font-size:1.625rem;font-weight:650;letter-spacing:-.04em}
.line{display:grid;grid-template-columns:6rem minmax(0,1fr) 5rem;gap:.65rem;
align-items:center;margin-top:.75rem;font-size:.9rem}
.line svg{width:100%;height:.6rem;border-radius:4px;
  background:var(--track);fill:var(--mint)}
.error svg,.denied svg{fill:var(--error)}
.pair article+article svg{fill:var(--accent)}
.line b{text-align:right}
details{margin:.7rem 0;padding:0}
summary{cursor:pointer;padding:.95rem 1.1rem}
summary:hover,tr:hover{background:var(--wash)}
.scroll:focus-visible{outline-offset:-3px}
.scroll{overflow:auto}
table{width:100%;border-collapse:collapse;font-size:.92rem}
td,th{padding:.7rem 1rem;border-top:1px solid var(--line);text-align:right;
white-space:nowrap}
thead{background:var(--wash)}
th:first-child{text-align:left;white-space:normal;min-width:8rem}
@media(max-width:760px){
.grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:.6rem}
.pair{grid-template-columns:1fr}}
@media(max-width:480px){
.grid{grid-template-columns:1fr}
.line{grid-template-columns:5rem 1fr 4rem;gap:.4rem}}
"""


def _value(row: Dict[str, Any], key: str) -> str:
    value = row.get(key)
    if (
        key == "tokens"
        and row["model_calls"]
        and row["usage_known"] == row["model_calls"]
    ):
        value = row["prompt_tokens"] + row["completion_tokens"]
    if type(value) is not int:
        return "Unknown"
    if key.endswith("_nusd"):
        dollars, nanos = divmod(value, 10**9)
        return f"${dollars:,}.{nanos:09}".rstrip("0").rstrip(".")
    if key.endswith("_bp"):
        return f"{value / 100:.2f}%"
    return f"{value:,}" + (" ms" if key.endswith("_ms") else "")


def _cards(row: Dict[str, Any], baseline: Optional[Dict[str, Any]]) -> str:
    def val(key: str) -> str:
        return _value(row, key)

    priced = row["model_calls"] - row["unpriced"]
    spend = (
        f"Known subtotal {val('known_cost_nusd')}"
        if priced and row["unpriced"]
        else f"Per successful call {val('cost_per_success_nusd')}"
    )
    metrics = (
        (
            "Events",
            "count",
            f"Model calls {val('model_calls')} · Retries {val('retries')}",
        ),
        ("Error rate", "error_bp", f"Errors {val('errors')}"),
        ("Quality", "quality_bp", f"Scored events {val('scored')}"),
        ("Latency · p95", "p95_ms", f"p50 {val('p50_ms')} · p99 {val('p99_ms')}"),
        ("Spend · USD", "cost_nusd", spend),
        (
            "Tokens",
            "tokens",
            f"Prompt {val('prompt_tokens')} · Completion {val('completion_tokens')}"
            f"<br>Cached {val('cached_tokens')} · Reasoning {val('reasoning_tokens')}",
        ),
    )
    cards = []
    for label, key, detail in metrics:
        previous = f"<p>Baseline {_value(baseline, key)}</p>" if baseline else ""
        cards.append(
            f"<article><dl><dt>{label}</dt><dd>{val(key)}</dd></dl>"
            f"{previous}<p>{detail}</p></article>"
        )
    return '<div class="grid">' + "".join(cards) + "</div>"


def _bar(label: str, count: int, total: int, coverage: bool = False) -> str:
    width = count * 100 / total if total else 0
    text = f"{count} / {total}" if coverage else str(count)
    return (
        f'<div class="line {label}">{label.capitalize()}'
        f'<svg aria-hidden="true"><rect width="{width:.4f}%" height="100%"/></svg>'
        f"<b>{escape(text)}</b></div>"
    )


def _charts(row: Dict[str, Any]) -> str:
    statuses = "".join(
        _bar(status, row["status_counts"][status], row["count"])
        for status in ("ok", "error", "denied", "cancelled", "miss")
    )
    calls = row["model_calls"]
    return (
        '<div class="grid pair"><article><h2>Event outcomes</h2>'
        f"{statuses}</article><article><h2>Coverage</h2>"
        "<p>Timing and scores cover events. Usage and pricing cover model calls.</p>"
        + _bar("timed", row["timed"], row["count"], True)
        + _bar("scored", row["scored"], row["count"], True)
        + _bar("usage", row["usage_known"], calls, True)
        + _bar("priced", calls - row["unpriced"], calls, True)
        + "</article></div>"
    )


def _tables(report: Dict[str, Any]) -> str:
    columns = ("count", "error_bp", "p95_ms", "quality_bp", "tokens", "cost_nusd")
    tables: List[str] = []
    for field in ("agent", "model", "workflow", "tool", "kind", "producer"):
        groups = report["by_" + field]
        if not groups:
            continue
        ranked = sorted(groups, key=lambda name: (-groups[name]["count"], name))[
            :_LIMIT
        ]
        rows = []
        for name in ranked:
            cells = "".join(f"<td>{_value(groups[name], key)}</td>" for key in columns)
            rows.append(f'<tr><th scope="row">{escape(name)}</th>{cells}</tr>')
        title = field.capitalize() + "s"
        opened = " open" if not tables else ""
        tables.append(
            f"<details{opened}><summary>{title} "
            f"<small>· {len(rows)} of {len(groups)}</small></summary>"
            f'<div class="scroll" tabindex="0" role="region" aria-label="{title}">'
            f'<table aria-label="{title}"><thead><tr><th>Name</th><th>Events</th>'
            "<th>Error rate</th><th>p95</th><th>Quality</th><th>Tokens</th>"
            f"<th>USD</th></tr></thead><tbody>{''.join(rows)}</tbody>"
            "</table></div></details>"
        )
    return "".join(tables)


def render(
    report: Dict[str, Any],
    alerts: Sequence[str],
    *,
    baseline: Optional[Dict[str, Any]] = None,
) -> str:
    """Render summarize outputs and alert codes as standalone UTF-8 HTML."""
    tenant = report["tenant"]
    if baseline and tenant and baseline["tenant"] and baseline["tenant"] != tenant:
        raise ValueError("cannot compare Observe tenants")
    digest = b64encode(sha256(_CSS.encode()).digest()).decode()
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';
base-uri 'none'; form-action 'none'; style-src 'sha256-{digest}'">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>MAPLE Observe</title><style>{_CSS}</style></head>
<body><header><div><h1>{_LOGO} Observe</h1>
<b>Tenant · {escape(tenant or 'Unknown')}</b></div></header><main>"""
    if alerts:
        items = "".join(f"<li>{escape(code)}</li>" for code in alerts)
        page += f"<aside><h2>Alerts</h2><ul>{items}</ul></aside>"
    page += '<div class="row"><h2>Window overview</h2><p>Offline snapshot</p></div>'
    if not report["count"]:
        page += (
            "<p>No events in this window. Select a wider range or record events.</p>"
        )
    if report["count"] or baseline:
        page += _cards(report, baseline)
    if report["count"]:
        page += _charts(report)
        page += "<h2>Breakdown</h2><p>Ranked by event count, up to 20 per group.</p>"
        page += _tables(report)
    return page + "</main></body></html>"
