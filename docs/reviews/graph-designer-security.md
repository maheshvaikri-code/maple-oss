# Graph Designer security review

**G4 decision — pass for private local development.** No blocking findings in
`37e5087..ab3490a` against the [brief](../briefs/graph-designer.md) and
[ADR 216](../adr/216-graph-designer.md). This review does not authorize a release.

## Trust boundaries

- The host owns the terminal and SQLite file. The CLI prints both role links
  deliberately. Captured terminal output grants access until shutdown. Keep the
  directory private and use only synthetic policy operands because auditors can
  read saved definitions.
- The server binds IPv4 loopback, verifies Host and any supplied Origin, and
  checks a single bearer credential before reading the API body. The browser
  removes the fragment and uses an in-memory token. Static paths are fixed,
  labels use text nodes, and the response policy restricts scripts to self.
- Studio rejects auditor validation, saves and simulations before dispatch.
  It checks fields and identifiers, uses bound SQL parameters and serializes
  the latest-version check with insertion. Authentication keys never enter
  the persistence API.
- JSON byte and depth limits, duplicate rejection, a connection cap and socket
  timeouts constrain transport work. Graph admission rejects nested graphs.
  Harness runs synthetic handlers with bounded fixtures and node entries.
  Stored reports contain routing metadata and decision codes without state
  or fixture values. A trusted editor can still fill the finite history.

## Local evidence

Ran `python -B -m pytest -p no:cacheprovider -q tests/designer/test_{server,studio}.py`.
The run emitted a pytest-asyncio deprecation warning about the default fixture
loop scope. Its final line was

```text
============================== 32 passed in 2.84s ==============================
```

Pattern checks for private-key headers, common credential prefixes, URL
credentials and long token strings returned zero matches in outgoing additions
and in tracked designer code and tests. Reviewed the token handling and error
paths separately. `git diff --check 37e5087..ab3490a` produced no output.

The packaging diff adds static files only. No dependencies changed.
`pip-audit --local --dry-run --progress-spinner off` reported

```text
INFO:pip_audit._audit:Dry run: would have audited 91 packages
No known vulnerabilities found
```

The dry run only inventoried packages. It did not check advisories. A current
dependency audit remains a G5 release check outside this offline G4 review.

## G5 local security disposition at b738368

**Pass for the private, synthetic, loopback-only scope.** No security blockers
in the additional browser and test changes from `ab3490a..b738368`.
The UI disables controls until the relevant session or document loads.
Missing condition keys remain visible and require explicit correction.
Grouped route labels reach the DOM through text content and title properties.
The server remains responsible for authorizing every action. There are no
new dependencies, credential sinks, remote resources or server changes.

Reviewed the expanded browser assertions for empty auditor sessions, direct
auditor write denial, stale saves and pinned revisions. I did not run that
browser walkthrough in this review. The additional commit scan had zero
credential-pattern matches and `git diff --check ab3490a..b738368` was silent.
Local output from `node --test tests/designer/canvas.test.mjs` included

```text
ℹ tests 5
ℹ suites 0
ℹ pass 5
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
```

This local sign-off leaves the advisory check above open for release.
