# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Private, self-contained administrative snapshots for MAPLE Connect."""

from base64 import b64encode
from hashlib import sha256
from html import escape
from math import isfinite
from typing import Dict

from .contract import ConnectError

__all__ = ["render_dashboard"]

_CONDITIONS = ("healthy", "degraded", "recovering", "unavailable", "unknown")
_PATHS = {
    "operations": "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
    "enabled": "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M8 12l3 3 5-6",
    "flight": "M2 12h5l3-9 4 18 3-9h5",
    "circuit": "M4 10a8 8 0 1 1 2 8M4 4v6h6M12 8v5m0 3v.1",
    "print": "M6 8V3h12v5M6 17H3V8h18v9h-3M6 13h12v8H6zM17 10.5h1",
    "lock": "M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3M12 14v3",
    "search": "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M15 15l6 6",
    "arrow": "M6 9l6 6 6-6",
}


def _icon(name: str) -> str:
    return (
        f'<svg aria-hidden="true" class="{name}" viewBox="0 0 24 24">'
        f'<path d="{_PATHS[name]}"/></svg>'
    )


def _count(value: object) -> int:
    if type(value) is not int or not 0 <= value < 2**64:
        raise ConnectError("invalid")
    return value


def _seconds(value: object) -> str:
    if type(value) is int:
        return str(_count(value))
    if type(value) is float and isfinite(value) and value >= 0:
        return f"{value:g}"
    raise ConnectError("invalid")


def _row(row: object) -> str:
    if type(row) is not dict:
        raise ConnectError("invalid")
    name = row.get("operation")
    health = row.get("health")
    limits = row.get("limits")
    if (
        type(name) is not str
        or not 0 < len(name) <= 129
        or not name.isprintable()
        or type(health) is not dict
        or type(limits) is not dict
        or type(row.get("enabled")) is not bool
        or type(row.get("attached")) is not bool
    ):
        raise ConnectError("invalid")
    condition = health.get("condition")
    circuit = health.get("state")
    active = _count(health.get("in_flight"))
    capacity = _count(limits.get("concurrency"))
    if (
        type(condition) is not str
        or condition not in _CONDITIONS
        or type(circuit) is not str
        or circuit not in ("open", "closed", "half_open")
        or not capacity
        or active > capacity
    ):
        raise ConnectError("invalid")
    revision = _count(row.get("revision"))
    policy = "Enabled" if row["enabled"] else "Disabled"
    binding = "Attached" if row["attached"] else "Detached"
    metrics = {
        "Successful calls": _count(health.get("successes")),
        "Failed calls": _count(health.get("failures")),
        "Expired leases": _count(health.get("expired")),
        "Retry after": _seconds(health.get("retry_after")) + " s",
        "Busy": _count(health.get("busy")),
        "Rate limited": _count(health.get("rate_limited")),
        "Circuit rejections": _count(health.get("circuit_open")),
        "Cooldown": _seconds(limits.get("cooldown")) + " s",
        "Consecutive failures": _count(health.get("consecutive_failures")),
        "Trip threshold": _count(limits.get("failures")),
    }
    entry = "<div><dt>{}</dt><dd>{}</dd></div>"
    stats = "".join(entry.format(k, v) for k, v in metrics.items())
    return f"""
<details data-policy="{policy}" data-binding="{binding}"
 data-health="{condition}"
 data-active="{active}" data-revision="{revision}">
<summary>
<span><strong>{escape(name)}</strong><small>Revision {revision}</small></span>
<span>{policy}<small>{binding}</small></span>
<span>{_count(row.get('actors'))}<small class="mobile">Actors</small></span>
<span>{active} / {capacity}
<progress aria-label="In flight" max="{capacity}" value="{active}"></progress>
<small class="mobile">In flight</small></span>
<span>{_count(limits.get('calls'))} calls
<small>per {_seconds(limits.get('window'))} s</small></span>
<span><b class="{condition}">{condition.title()}</b>
<small>Circuit {circuit.replace('_', '-')}</small></span>
{_icon('arrow')}</summary>
<dl>{stats}</dl></details>"""


def _digest(source: str) -> str:
    return b64encode(sha256(source.encode()).digest()).decode("ascii")


def render_dashboard(report: Dict[str, object]) -> str:
    """Render a distributed manager report as private UTF-8 HTML.

    Only share with authorized operators. Operation names must be opaque
    identifiers. Malformed reports raise ConnectError("invalid").
    """
    if type(report) is not dict:
        raise ConnectError("invalid")
    operations = report.get("operations")
    if type(operations) is not list or len(operations) > 1024:
        raise ConnectError("invalid")
    _count(report.get("revision"))
    rows = "".join(_row(op) for op in operations)
    attached = sum(op["attached"] for op in operations)
    observe = _count(report.get("observe_failures"))
    audit = _count(report.get("audit_failures"))
    enabled = sum(op["enabled"] for op in operations)
    active = sum(op["health"]["in_flight"] for op in operations)
    opened = sum(op["health"]["state"] == "open" for op in operations)
    option = '<option value="{}">{}</option>'
    options = "".join(option.format(c, c.title()) for c in _CONDITIONS)
    empty = "" if rows else "<p>No operations registered</p>"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';
 base-uri 'none'; form-action 'none'; style-src 'sha256-{_digest(_CSS)}';
 script-src 'sha256-{_digest(_JS)}'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Connector overview · MAPLE Connect</title><style>{_CSS}</style></head>
<body>
<header><div class="wrap">
<svg class="mark" viewBox="0 0 32 32" aria-hidden="true">
<path fill="#68e4c5" d="M1 26V6l15 10L31 6v20h-6V17l-9 6-9-6v9z"/>
<path fill="#fff" d="m10 7 6-4 6 4-6 4z"/></svg>
<strong>MAPLE</strong> Connect
<span>{_icon('lock')} Read-only snapshot</span>
</div></header>
<main class="wrap">
<div class="heading"><div><h1>Connector overview</h1>
{attached} of {len(operations)} operations attached to this worker</div>
<button id="print" hidden>{_icon("print")} Print</button></div>
<section aria-label="Registry totals">
<div>{_icon('operations')} Operations<strong>{len(operations)}</strong></div>
<div>{_icon('enabled')} Enabled<strong>{enabled}</strong></div>
<div>{_icon('flight')} In flight<strong>{active}</strong></div>
<div>{_icon('circuit')} Open circuits<strong>{opened}</strong></div>
</section>
<article aria-label="Operation registry">
<div class="heading"><h2>Operations</h2>
<output aria-live="polite" id="count"></output></div>
<div id="filters" hidden>
<label>{_icon("search")}
<input type="search" id="search" placeholder="Search operations"
 aria-label="Search operations"></label>
<select id="policy" aria-label="Policy or attachment">
<option value="">All policies</option>
<option>Enabled</option><option>Disabled</option>
<option>Attached</option><option>Detached</option></select>
<select id="health" aria-label="Health">
<option value="">All health states</option>{options}</select>
<select id="sort" aria-label="Sort operations">
<option value="name">Name A–Z</option>
<option value="revision">Highest revision</option>
<option value="active">Most in flight</option></select>
<button id="reset">Reset</button>
</div>
<div class="columns" aria-hidden="true">
<span>Operation</span><span>Policy</span><span>Actors</span>
<span>In flight</span><span>Rate limit</span><span>Health</span></div>
<div id="rows">{rows}</div>{empty}
<p id="none" hidden>No matches. Reset filters to see all operations.</p>
</article>
<footer>Observe failures <strong>{observe}</strong>
 · Audit failures <strong>{audit}</strong></footer>
</main><script>{_JS}</script></body></html>"""


_JS = """
'use strict';
const get = id => document.getElementById(id);
const rows = [...document.querySelectorAll('details')];
const nameOf = row => row.querySelector('strong').textContent.toLowerCase();
function filter() {
  const query = get('search').value.trim().toLowerCase();
  const policy = get('policy').value;
  const health = get('health').value;
  let shown = 0;
  for (const row of rows) {
    const data = row.dataset;
    row.hidden = Boolean(!nameOf(row).includes(query) ||
      (policy && data.policy !== policy && data.binding !== policy) ||
      (health && data.health !== health));
    if (!row.hidden) shown++;
  }
  get('count').textContent = shown + ' of ' + rows.length;
  get('none').hidden = shown !== 0;
}
function sort() {
  const key = get('sort').value;
  rows.sort((a, b) => {
    if (key === 'revision') {
      const x = BigInt(a.dataset.revision), y = BigInt(b.dataset.revision);
      if (x !== y) return x > y ? -1 : 1;
    }
    const delta = key === 'active' ? b.dataset.active - a.dataset.active : 0;
    return delta || nameOf(a).localeCompare(nameOf(b), 'en');
  });
  get('rows').replaceChildren(...rows);
}
get('print').hidden = false;
get('print').onclick = () => window.print();
if (rows.length) {
  get('filters').hidden = false;
  get('filters').oninput = filter;
  get('sort').onchange = sort;
  get('reset').onclick = () => {
    get('search').value = '';
    for (const select of document.querySelectorAll('select')) {
      select.selectedIndex = 0;
    }
    sort();
    filter();
    get('search').focus();
  };
  sort();
  filter();
}
"""

_CSS = """
:root {
  --ink:#15263e; --quiet:#506177; --line:#dbe3ec; --mint:#057764;
  --wash:#f4f7fb; --blue:#244fc9;
  font:15px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;
  color:var(--ink); background:var(--wash); font-variant-numeric:tabular-nums;
}
* { box-sizing:border-box }
[hidden] { display:none !important }
body, h1, h2, dl, dd { margin:0 }
.wrap { width:min(1160px,92%); margin:auto }
header { background:#10253d; color:white }
header .wrap, header span, button, .heading, #filters {
  display:flex; align-items:center; gap:10px;
}
header .wrap { min-height:70px; font-size:19px; gap:6px }
header strong { letter-spacing:.05em }
header span { margin-left:auto; font-size:14px; color:#caf3ec }
svg {
  width:19px; height:19px; fill:none; stroke:currentColor; stroke-width:1.8;
  stroke-linecap:round; stroke-linejoin:round; flex:none;
}
.mark { width:34px; height:34px; stroke:none; margin-right:5px }
.heading { justify-content:space-between; color:var(--quiet) }
main>.heading { padding:36px 0 24px }
h1,h2 { color:var(--ink); letter-spacing:-.035em }
h1 { font-size:clamp(24px,4vw,34px); margin-bottom:3px }
h2 { font-size:21px }
section,dl { display:grid; grid-template-columns:repeat(4,1fr); gap:16px }
article, section div {
  background:white; border:1px solid var(--line); border-radius:14px;
  box-shadow:0 2px 4px #182f4d06;
}
section div { padding:21px; color:var(--quiet); font-weight:500 }
section strong { display:block; font-size:31px; color:var(--ink);
  margin-top:7px }
section svg { float:right; width:40px; height:40px;
  border-radius:12px; padding:9px }
.operations { color:var(--blue); background:#e9f0ff }
.enabled, .healthy { color:var(--mint); background:#def7ed }
.flight, .recovering { color:#6542b6; background:#f0ebff }
.circuit, .degraded { color:#894800; background:#fff1d9 }
.unavailable { color:#ad243e; background:#ffeaed }
.unknown { color:var(--quiet); background:#edf1f6 }
article { margin-top:26px }
article .heading { padding:20px 24px }
#filters { padding:0 24px 20px; flex-wrap:wrap }
button,input,select {
  background:white; border:1px solid #8391a4; border-radius:8px;
  padding:0 12px; min-height:44px; font:inherit; color:var(--ink);
}
button, select, summary { cursor:pointer }
button { font-weight:600; justify-content:center }
button:hover,select:hover,summary:hover { background:var(--wash) }
#print { color:white; background:#193e61; border:none; padding:0 18px }
#print:hover { background:#28557d }
:focus-visible { outline:3px solid var(--blue); outline-offset:2px }
label { flex:1 1 235px; position:relative }
label svg { position:absolute; top:13px; left:14px; color:var(--quiet) }
input { width:100%; padding-left:42px }
input::placeholder { color:var(--quiet) }
summary,.columns {
  display:grid; gap:15px; align-items:center; padding:17px 24px;
  grid-template-columns:2fr 1fr .7fr 1fr 1fr 1.15fr 20px;
  border-top:1px solid var(--line); overflow-wrap:anywhere;
}
.columns {
  font-size:12px; text-transform:uppercase; letter-spacing:.065em;
  font-weight:600; color:var(--quiet); padding-block:12px;
  background:var(--wash);
}
summary::-webkit-details-marker { display:none }
summary strong { font-family:ui-monospace,monospace; font-size:14px }
small,dt,footer,output { font-size:13px; color:var(--quiet) }
small { display:block; margin-top:4px }
@media(min-width:901px) {
  .mobile { position:absolute; width:1px; height:1px; clip-path:inset(50%) }
}
progress {
  display:block; margin-top:7px; width:85%; height:7px;
  accent-color:var(--mint);
}
b {
  display:inline-block; font-size:13px; font-weight:600;
  padding:3px 10px; border-radius:18px;
}
b::before { content:"●"; margin-right:6px; font-size:11px }
[open] .arrow { transform:rotate(180deg) }
dl { background:var(--wash); padding:22px 24px; overflow-wrap:anywhere }
dd { font-weight:600 }
p,footer { padding:22px; text-align:center }
@media(max-width:900px) {
  section,dl { grid-template-columns:repeat(2,1fr) }
  .columns { display:none }
  summary { grid-template-columns:repeat(3,1fr); position:relative }
  summary span:first-child { grid-column:1/4; padding-right:30px }
  summary span:last-of-type { grid-column:2/4 }
  .arrow { position:absolute; top:20px; right:15px }
  #filters>* { flex:auto }
  #filters label { flex-basis:100% }
}
@media(max-width:540px) {
  header .wrap { flex-wrap:wrap; padding:12px 0 }
  header span { width:100%; font-size:13px }
  section { gap:10px; font-size:14px }
  section svg { float:none; display:block; width:34px; height:34px;
    margin-bottom:8px }
  section strong { font-size:24px; margin:0 }
  section div, summary, dl, article .heading { padding:14px }
  #filters { padding:0 14px 14px }
  #print { padding:0 10px }
  main>.heading { padding:20px 0 }
}
@media print {
  :root,header { background:white; color:black }
  header span { color:black }
  .mark,#filters,#print,.arrow { display:none }
  .wrap { width:100% }
  details { break-inside:avoid }
}
"""
