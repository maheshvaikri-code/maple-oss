# MAPLE Web security review

24 December 2026 · G5 · Security Reviewer · `b186465..6d0fa75`

**Pass for the [local pilot](../briefs/maple-web.md)** with non-sensitive examples on a trusted origin. No blocking findings. This review covers the scope in [ADR 191](../adr/191-maple-web.md). Remote execution, tenant data and shared-device isolation require separate review.

## Boundaries and retention

- The server binds to IPv4 loopback, checks the Host and port, accepts GET and HEAD for a fixed asset map, and never builds filesystem paths from requests. The content policy restricts scripts and workers to the same origin and denies connections, framing and form submissions.
- Form and restored data enter a bounded parser. Supplier names render through DOM values and text. Each comparison uses three fixed workers. Validation checks task and reply identities, roles, context, types and lengths. Cancellation, timeout and failure trigger worker cleanup. The operator supplies approval flags and trusts the bundled checks. No order or external action follows.
- Full runs contain supplier details. Save explicitly replaces one IndexedDB record. Restore validates it before use. Clear removes that record while the displayed form remains. Same-origin code and anyone using the profile can access saved inputs until replaced, cleared or evicted. There is no automatic expiration. Use test data only.
- Manual export constructs four events with fixed labels, generated identifiers, timing and status. The workflow status reveals whether any offer qualified. It omits offers and messages. The downloaded file remains under operator control after clearing the checkpoint. No telemetry client or payload logging appeared in the reviewed runtime.
- The browser test uses an argument array and a timeout for the Python subprocess. The interpreter and screenshot destinations are trusted local test configuration.

## Evidence

A local regex scan checked common provider tokens, private keys, credential assignments, bearer values, credentials in URLs and suspect filenames. Gitleaks was unavailable. The four working-tree matches were pre-existing prose and an example in CHANGELOG.md lines 1644–1645, 1697 and 1708–1709. No credentials were identified in the changes.

```text
Outgoing patches credential pattern matches: 0
URL hosts: ['127.0.0.1', 'registry.npmjs.org']
Working tree changes credential pattern matches: 4
URL hosts: ['127.0.0.1', 'github.com', 'registry.npmjs.org', 's2.dev']
Suspect filenames: 0
```

The lockfile pins TypeScript and Playwright for compilation and Chrome testing. Playwright Core and optional macOS fsevents complete the development tree. Licenses are Apache-2.0 and MIT. Use the documented installation with lifecycle scripts disabled. There are no runtime packages.

From `apps/maple-web`, `npm audit` returned

```text
found 0 vulnerabilities
```

Summary from `node --test tests/*.test.mjs` against the installed build

```text
ℹ tests 22
ℹ suites 0
ℹ pass 22
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 97.390125
```

Browser and full Python execution are tracked separately by QA.
