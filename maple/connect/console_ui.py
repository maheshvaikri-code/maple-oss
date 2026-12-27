# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Private administration client for MAPLE Connect."""

from .admin_dashboard import _CONDITIONS
from .admin_dashboard import _CSS as _DASHBOARD
from .admin_dashboard import _digest, _icon

__all__ = ["console_html"]


def console_html() -> str:
    """Serve as UTF-8 HTML alongside authenticated snapshot, change and events.

    Hosts must authorize every request, prevent framing and disable caching.
    This static shell contains no session state or tenant information.
    """
    options = "".join(f'<option value="{c}">{c.title()}</option>' for c in _CONDITIONS)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';
 base-uri 'none'; form-action 'none'; connect-src 'self';
 style-src 'sha256-{_digest(_CSS)}'; script-src 'sha256-{_digest(_JS)}'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Operations console · MAPLE Connect</title><style>{_CSS}</style></head>
<body>
<header><div class="wrap">
<svg class="mark" viewBox="0 0 32 32" aria-hidden="true">
<path fill="#68e4c5" d="M1 26V6l15 10L31 6v20h-6V17l-9 6-9-6v9z"/>
<path fill="#fff" d="m10 7 6-4 6 4-6 4z"/></svg>
<strong>MAPLE</strong> Connect
<span>{_icon('lock')} <output id="role">Private console</output></span>
</div></header>
<main class="wrap">
<div class="heading"><div><h1>Operations console</h1>
<div id="status" role="status"></div></div>
<button id="refresh" disabled>Refresh</button></div>
<noscript>Enable JavaScript to load the operations console.</noscript>
<div id="snapshot" hidden>
<section aria-label="Registry totals">
<div>{_icon('operations')} Operations<strong id="total"></strong></div>
<div>{_icon('enabled')} Enabled<strong id="enabled"></strong></div>
<div>{_icon('flight')} In flight<strong id="flight"></strong></div>
<div>{_icon('circuit')} Open circuits<strong id="open"></strong></div>
</section>
<aside aria-label="Routing"><strong>Region priority</strong>
<ol id="regions"></ol><span id="routing"></span></aside>
<article aria-labelledby="registry">
<div class="heading"><h2 id="registry">Operations</h2><output id="count"></output></div>
<div id="filters">
<label>{_icon("search")}
<input type="search" id="search" placeholder="Search operations"
 autocomplete="off" aria-label="Search operations"></label>
<select id="policy" aria-label="Policy"><option value="">All policies</option>
<option>Enabled</option><option>Paused</option></select>
<select id="health" aria-label="Health">
<option value="">All health states</option>{options}</select>
<button id="reset">Reset</button></div>
<table aria-labelledby="registry"><thead><tr>
<th>Operation</th><th>Policy</th><th>Health</th><th>In flight</th>
<th>Successful</th><th>Failed</th><th id="actions" hidden>Action</th>
</tr></thead><tbody id="rows"></tbody></table>
<p id="empty" hidden></p></article>
<article id="audit" hidden>
<div class="heading"><h2 id="costs">Usage by region</h2></div>
<p id="unpriced" hidden>Usage unavailable. Refresh to check again.</p>
<table id="costTable" aria-labelledby="costs"><thead><tr>
<th>Region</th><th>Operation</th><th>Calls</th><th>Successful</th>
<th>Failed</th><th>Denied</th><th>Incomplete</th><th>Est. USD</th>
</tr></thead><tbody id="usage"></tbody></table>
<div class="heading"><h2 id="history">Audit events</h2></div>
<div class="heading pager"><output id="page"></output>
<button id="first">First page</button><button id="more">Next page</button></div>
<table aria-labelledby="history"><thead><tr>
<th>Time (UTC)</th><th>Region</th><th>Operation</th><th>Actor</th>
<th>Event</th><th>Request ID</th>
</tr></thead><tbody id="events"></tbody></table>
</article></div></main>
<dialog id="confirm" aria-labelledby="question">
<h2 id="question"></h2><p id="effect"></p>
<div class="heading"><button id="cancel" autofocus>Cancel</button>
<button id="apply"></button></div></dialog>
<script>{_JS}</script></body></html>"""


_CSS = _DASHBOARD + """
main { padding-bottom:48px }
header output { color:inherit; text-transform:capitalize; font-size:inherit }
#refresh,#apply { background:#006b60; color:white; border:none; padding:0 20px }
#refresh:hover,#apply:hover { background:#00564e }
button:disabled { opacity:.65; cursor:default }
#status.error { color:var(--error); font-weight:600 }
aside,ol,.pager { display:flex; align-items:center; flex-wrap:wrap; gap:12px }
aside { margin-top:22px; color:var(--quiet); font-size:14px }
ol { list-style:none; padding:0; margin:0; counter-reset:region }
li { counter-increment:region; overflow-wrap:anywhere }
li::before {
  content:counter(region); display:inline-block; text-align:center;
  min-width:22px; margin-right:6px; background:#dae5fb; color:#1745bc;
  border-radius:20px; font-size:13px; font-weight:bold;
}
table {
  width:100%; border-spacing:0; font-size:14px; text-align:left;
  overflow-wrap:anywhere;
}
th,td { padding:12px; border-top:1px solid var(--line) }
th { color:var(--quiet); background:var(--wash); font-size:13px }
th:first-child,td:first-child { padding-left:24px }
th:last-child,td:last-child { padding-right:24px }
#rows td:first-child,#events td:last-child { max-width:18rem }
#rows td:first-child { font-weight:600; font-family:ui-monospace,monospace }
#rows small { font:13px/1.4 system-ui,sans-serif }
#rows td button { width:100%; color:var(--mint) }
tbody tr:hover { background:var(--wash) }
#usage tr:first-child { font-weight:bold; background:var(--wash) }
article .pager { padding-top:0 }
#page { margin-right:auto }
dialog {
  width:min(420px,92%); padding:24px; color:var(--ink); border:none;
  border-radius:8px; background:var(--surface); overflow-wrap:anywhere;
}
dialog::backdrop { background:#10253d99 }
dialog p { text-align:left; padding:0; margin:16px 0 24px }
@media(max-width:940px) {
  thead { position:absolute; width:1px; height:1px; clip-path:inset(50%) }
  tbody,tr,td { display:block }
  tr { padding:12px 18px; border-top:1px solid var(--line) }
  td,td:first-child,td:last-child {
    padding:5px 0; border:none; display:flex; justify-content:space-between;
    text-align:right; gap:12px; align-items:center;
  }
  #rows td:first-child,#events td:last-child { max-width:none }
  td::before {
    content:attr(data-label); color:var(--quiet); flex:none;
    font:13px system-ui,sans-serif;
  }
  #rows td button { width:auto }
  td span { min-width:0 }
}
@media(max-width:540px) {
  main>.heading { align-items:flex-start; flex-wrap:wrap }
  #filters>* { min-width:0 }
  #page { width:100% }
}
"""

_JS = r"""
'use strict';
const get = id => document.getElementById(id);
const text = (id, value) => { get(id).textContent = value; };
function check(valid) {
  if (!valid) throw new Error('Invalid response');
}
function number(value) {
  check(Number.isSafeInteger(value) && value >= 0);
  return value;
}
function identifier(value) {
  check(typeof value === 'string' && /^[\w.:-]{1,129}$/.test(value));
  return value;
}
function element(tag, value) {
  const node = document.createElement(tag);
  node.textContent = value;
  return node;
}
function appendRow(body, values) {
  const table = get(body);
  const headers = table.closest('table').tHead.rows[0].cells;
  const row = table.insertRow();
  values.forEach((value, i) => {
    const cell = row.insertCell();
    cell.dataset.label = headers[i].textContent;
    cell.append(value);
  });
  return row;
}

// Serialize all requests, including page navigation, to avoid stale renders.
async function request(path, options = {}) {
  const controller = new AbortController();
  const abort = () => controller.abort();
  window.addEventListener('pagehide', abort);
  const timer = setTimeout(abort, 15000);
  try {
    const response = await fetch(path, {
      ...options, mode:'same-origin', credentials:'same-origin',
      redirect:'error', cache:'no-store', signal:controller.signal
    });
    check(response.ok);
    if (!options.method) return await response.json();
  } finally {
    clearTimeout(timer);
    window.removeEventListener('pagehide', abort);
  }
}

function filter() {
  const rows = get('rows').rows;
  const query = get('search').value.trim().toLowerCase();
  const policy = get('policy').value;
  const health = get('health').value;
  let count = 0;
  for (const row of rows) {
    row.hidden = !row.dataset.name.toLowerCase().includes(query) ||
      (policy && policy !== row.dataset.policy) ||
      (health && health !== row.dataset.health);
    if (!row.hidden) count++;
  }
  text('count', count + ' of ' + rows.length);
  get('empty').hidden = count !== 0;
  text('empty', rows.length ? 'No matches. Reset the filters to see all operations.'
                            : 'No operations registered.');
}
get('filters').oninput = filter;
get('reset').onclick = () => {
  for (const id of ['search','policy','health']) get(id).value = '';
  filter();
  get('search').focus();
};

function confirmChange(op, csrf) {
  const action = op.enabled ? 'Pause' : 'Resume';
  text('question', action + ' ' + op.operation + '?');
  text('effect', 'Revision ' + op.revision + '. ' + (op.enabled ?
    'Block new calls across all workers. Calls in flight may finish.' :
    'Allow new calls across workers, subject to existing access rules.'));
  text('apply', action);
  get('apply').onclick = () => {
    get('confirm').close();
    refresh({operation:op.operation, enabled:!op.enabled, expected:op.version}, csrf);
  };
  get('confirm').showModal();
}
get('cancel').onclick = () => get('confirm').close();
get('confirm').onclose = () => { get('apply').onclick = null; };

function operation(op, operator, csrf) {
  const health = op.health;
  const condition = health.condition;
  check([...get('health').options].some(o => o.value && o.value === condition));
  check(['open','closed','half_open'].includes(health.state));
  check(typeof op.enabled === 'boolean' && typeof op.attached === 'boolean');
  const name = element('span', identifier(op.operation));
  name.append(element('small', 'Rev. ' + number(op.revision) + ' · ' +
    (op.attached ? 'Attached' : 'Detached')));
  const policy = op.enabled ? 'Enabled' : 'Paused';
  const badge = element('b', condition[0].toUpperCase() + condition.slice(1));
  badge.className = condition;
  const status = document.createElement('span');
  status.append(badge, element('small', 'Circuit ' + health.state.replace('_','-')));
  const cells = [name, policy, status,
    number(health.in_flight) + ' / ' + number(op.limits.concurrency),
    number(health.successes), number(health.failures)];
  if (operator) {
    check(typeof op.version === 'string' && op.version.length > 0);
    const action = op.enabled ? 'Pause' : 'Resume';
    const button = element('button', action);
    button.setAttribute('aria-label', action + ' ' + op.operation);
    button.onclick = () => confirmChange(op, csrf);
    cells.push(button);
  }
  const row = appendRow('rows', cells);
  Object.assign(row.dataset, {name:op.operation, policy, health:condition});
}

function render({role, operations, regions, csrf}) {
  check(['viewer','operator','auditor'].includes(role));
  const operator = role === 'operator';
  if (operator) check(typeof csrf === 'string' && csrf.length > 0);
  check(Array.isArray(operations) && Array.isArray(regions.order));
  get('actions').hidden = !operator;
  for (const op of operations) operation(op, operator, csrf);
  filter();
  text('total', operations.length);
  text('enabled', operations.filter(op => op.enabled).length);
  text('open', operations.filter(op => op.health.state === 'open').length);
  text('flight', operations.reduce((n, op) => n + op.health.in_flight, 0));
  for (const region of regions.order) {
    get('regions').append(element('li', identifier(region)));
  }
  text('routing', regions.order.length ? '' :
    (regions.version === null ? 'Not configured' : 'All regions drained'));
  text('role', role + (operator ? '' : ' · read only'));
  get('snapshot').hidden = false;
}

function usageReport(usage) {
  check(Array.isArray(usage.rows));
  for (const row of [usage, ...usage.rows]) {
    const value = row.cost_micros;
    check(typeof value === 'string' || Number.isSafeInteger(value));
    check(/^\d+$/.test(value));
    const micros = String(value).padStart(7, '0');
    const cost = micros.slice(0, -6) + '.' + micros.slice(-6);
    appendRow('usage', [
      row === usage ? 'Total' : identifier(row.region),
      row === usage ? 'All' : identifier(row.operation),
      number(row.calls), number(row.successes), number(row.failed),
      number(row.denied), number(row.incomplete), cost
    ]);
  }
}

async function eventsPage(after) {
  const more = get('more'), first = get('first');
  get('refresh').disabled = first.disabled = more.disabled = true;
  text('page', 'Loading events…');
  try {
    const {events} = await request('./events?after=' + number(after));
    check(Array.isArray(events));
    if (!events.length) {
      text('page', after ? 'Last page reached.' : 'No events recorded.');
      first.disabled = !after;
      return;
    }
    get('events').replaceChildren();
    let last = after;
    for (const event of events) {
      check(number(event.id) > last && Number.isFinite(event.timestamp));
      last = event.id;
      appendRow('events', [
        new Date(event.timestamp * 1000).toISOString().slice(0,19).replace('T',' '),
        identifier(event.region), identifier(event.operation), identifier(event.actor),
        identifier(event.event), identifier(event.request_id)
      ]);
    }
    text('page', 'Event IDs ' + events[0].id + ' – ' + last);
    first.disabled = !after;
    more.disabled = false;
    more.onclick = () => eventsPage(last);
  } catch {
    get('events').replaceChildren();
    text('page', 'Events unavailable. Refresh to reload the audit history.');
  } finally {
    get('refresh').disabled = false;
  }
}
get('first').onclick = () => eventsPage(0);

function clearSnapshot() {
  get('snapshot').hidden = get('audit').hidden = true;
  for (const id of ['rows','usage','events','regions']) get(id).replaceChildren();
  text('role', 'Private console');
}

async function refresh(change, csrf) {
  if (get('refresh').disabled && change) return;
  get('refresh').disabled = true;
  clearSnapshot();
  get('status').className = '';
  text('status', change ? 'Saving policy…' : 'Loading operations…');
  try {
    if (change) {
      await request('./change', {
        method:'POST', headers:{'Content-Type':'application/json','X-Maple-CSRF':csrf},
        body:JSON.stringify(change)
      });
      text('status', 'Policy saved. Refreshing…');
    }
    const data = await request('./snapshot');
    render(data);
    text('status', (change ? 'Policy saved. ' : '') +
      'Updated at ' + new Date().toLocaleTimeString());
    if (data.role === 'auditor') {
      get('unpriced').hidden = data.usage !== null;
      get('costTable').hidden = data.usage === null;
      if (data.usage !== null) usageReport(data.usage);
      get('audit').hidden = false;
      await eventsPage(0);
    }
  } catch {
    clearSnapshot();
    get('status').className = 'error';
    text('status', change ?
      'Change unverified. Refresh to check the current policy before acting again.' :
      'Could not load operations. Check your session and refresh.');
  } finally {
    get('refresh').disabled = false;
    if (change) get('refresh').focus();
  }
}
window.addEventListener('pagehide', () => {
  get('confirm').close();
  clearSnapshot();
});
window.addEventListener('pageshow', event => {
  if (event.persisted) refresh();
});
get('refresh').onclick = () => refresh();
refresh();
"""
