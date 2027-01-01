# Network desks · Studio theme

Both signed pages embed the Designer artwork so the self-contained bundle and its asset allowlist stay unchanged. The network and policy desks follow the system theme.

## Chrome verification

From `apps/maple-web`, ran `node tests/networks.mjs` and `node tests/live.mjs` using the built SDK. Both exited 0.

```text
Browser supervisor passed: fixture inference 3 tokens, signed peer fixture, approved MCP fixture, inert review card.
Signed desk passed: three agents, review, keyboard, cancellation, redacted Observe export, clear, 320px, local-only.
TLS checks passed: exact hosts, origin, MIME, MCP session order, peer replay refusal and protected stream.
Local HTTPS passed: three origins, consent and denial, signed peer, real MCP session, mobile width, reset.
Modified client rejected before service start.
Qualified local HTTPS manifest SHA-256 badc884ff7a78c957da2954f86e1f4f3fa0d05fa4102e0b0d7328f5aa4c73771 Qwen disabled
```

Temporary Playwright probes in copies of the same suites checked the logo label, computed header, canvas, panel and primary colors, tabular figures, 3px keyboard focus and horizontal overflow with reduced motion. Inspected all 16 screenshots after allowing the browser to paint following resize. The completed ticket and empty policy desk retained the local status, controls and readable results in both themes. The 640 CSS pixel viewport approximates 200% reflow at 1280, without changing browser zoom. No screen-reader or optional Qwen run.

```text
Support desk · MAPLE light 1280 OK
Support desk · MAPLE light 1440 OK
Support desk · MAPLE light 320 OK
Support desk · MAPLE light 640 OK
Support desk · MAPLE dark 1280 OK
Support desk · MAPLE dark 1440 OK
Support desk · MAPLE dark 320 OK
Support desk · MAPLE dark 640 OK
MAPLE • Policy desk light 1280 OK
MAPLE • Policy desk light 1440 OK
MAPLE • Policy desk light 320 OK
MAPLE • Policy desk light 640 OK
MAPLE • Policy desk dark 1280 OK
MAPLE • Policy desk dark 1440 OK
MAPLE • Policy desk dark 320 OK
MAPLE • Policy desk dark 640 OK
```
