# Web Network V2 security review

G5 · Class L · Security Reviewer · 3167c3c8..a0b96fad

**Signed off for the private synthetic lab.** No blocking security findings in this range. Publication, production identity, remote federation and live tools remain outside this review. A current advisory scan remains outstanding before release.

## Trust boundaries

- Protect one-use grants, tenant state and pending host output. The browser supplies data only. A stale or misassigned request could otherwise dispatch another tenant's work or reveal an unapproved response.
- The gateway binds to loopback, checks Host and Origin, caps request size, depth, concurrency and rate, and sets CSP and no-store. Session exchange consumes a random code and replaces the previous token for that identity. Dispatch checks expiry and the role allowlist. The host derives tenant and actor. Only the operator can export events or change release and pause settings.
- Relay SQL uses parameters and tenant predicates. The host chooses private file paths. The relay checks ownership, modes and file identity. Offer acceptance requires the assigned peer, active lease, matching topic and exact revision. Acceptance authorizes one simulated lookup. A committed claim fences the callback, including uncertain outcomes. Branches require an owned, completed parent and receive fresh approval state.
- Review requires a separate tenant reviewer. The host releases frames only when relay and harness states agree, to the reviewer during review and to the tenant on completion. Topic, routing metadata and aggregate usage are visible within the tenant before approval. Observe events omit output and topic.
- Studio renders text through DOM text properties. The bounded journal contains synthetic data and no session grants. IndexedDB names separate lab and actor state for normal use. Same-origin scripts and local profile owners can access local storage. Use separate private profiles and discard them after testing. Terminal users can see all role codes. Role separation here models trusted local testing.
- The check launcher invokes a fixed Node script with grants via stdin, a timeout and no shell. The MCP fixture is in process. No new dependency, remote endpoint, dynamic executable path or browser-selected SQL appeared in the diff.

## Independent evidence

Ran the repository secret scanner with the full base SHA, then checked the 16 working files in the range using the same detector. Ran pytest on test_network_relay.py and test_mesh_lab.py. A separate temporary-directory check used a shared UUID for red and blue with different topics, examined every role before and after denial and checked both operators' exports.

```text
Secret scan clean across 6 commit(s).
Current changed files clean: 16
============================= 25 passed in 11.26s ==============================
Same UUID across two tenants: distinct jobs, reviewer-only before denial, no frames after denial, no topic in events
```

No manifest or lockfile changes. Local pip check and npm audit --offline --json produced the following output (npm excerpt).

```text
No broken requirements found.
    "vulnerabilities": {
      "info": 0,
      "low": 0,
      "moderate": 0,
      "high": 0,
      "critical": 0,
      "total": 0
    },
```

Offline npm results do not demonstrate current advisory coverage. pip check verifies compatibility only. pip-audit was unavailable and no external advisory service was contacted. Browser qualification is covered separately by QA.

## Follow-up through 06a32b1d

**G5 security sign-off confirmed for the private lab.** Reviewed the six changed files since a0b96fad. Release two independently checks both prior frames against the canonical handbook and recomputed word count. The extra offline step has no tool access. Its output remains subject to independent human review. The updated tests exercise rejection of changed history, the expected third frame, rollback pinning and withholding. No new authority or disclosure path appeared.

Re-ran both Python suites and the outgoing secret scan from 3167c3c8. Parsed the parent run's pip-audit JSON and counted every dependency, advisory and skip.

```text
26 passed in 0.49s
Secret scan clean across 9 commit(s).
Dependencies: 72 Vulnerabilities: 0 Skipped: []
```

This closes the earlier advisory evidence gap for the reviewed dependencies. The parent also reported zero vulnerabilities from npm audit --audit-level=high. I relied on the parent's npm result and inspected the Python report directly. No external calls were made in this review.
