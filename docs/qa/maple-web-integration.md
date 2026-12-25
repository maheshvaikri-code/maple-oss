# MAPLE Web · integration verification

24 December 2026 · macOS arm64 · [Operator and SDK guide](../../apps/maple-web/README.md)

## Base and work history

The fresh remote inventory had six branch tips. All were ancestors of b186465. The local branch check also reported no unmerged tips. Created feat/maple-web from b186465 rather than mixing the unstaged main README into development. The branch includes main a064ce5, Bot eb32522 and Observe b186465. No existing branch was rewritten or pushed.

The first browser pass exercised real workers and Python interoperability before the stylesheet was available. It failed mobile width. After loading the stylesheet, desktop and 390px checks passed. The role array was mutable for JavaScript callers until frozen. The new immutability regression failed first. Review found a stale Restore prompt after rerunning without edits. The browser assertion reproduced it and passed after f18332d.

## Reproduction

A clean git archive of f18332d was installed with npm ci --ignore-scripts. Node 24.24.0, strict TypeScript 5.9.3, installed Google Chrome and the local Core Python 3.12 environment. The compiled browser tests used an ephemeral server and a temporary profile. No vendor names or prices left the browser in metrics. The interoperability test intentionally sends a synthetic full run to the local Python verifier.

```text
found 0 vulnerabilities
ℹ tests 22
ℹ suites 0
ℹ pass 22
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
Core accepted 3 task/result pairs and 4 Observe events. Replay added 0.
Chrome passed: real workers, no match, save/reload/restore, clear, export, tie, abort, mobile layout and local requests.
```

Verified strict TypeScript, formatting with an isolated Prettier 3.10.3 installation, and the Python test bridge with Black, isort, flake8 and strict mypy from the repository root. The local server smoke check showed no database before an explicit save.

```text
Supplier comparison · MAPLE Web Northstar Supply $4,250  ·  5 days
Local databases before Save []
```

## Regression and scope

Ran the existing Python suite in this worktree alongside web development, including local PostgreSQL, NATS and opt-in harness drills. No Python runtime files changed. Two skips exercised absent-driver behavior, two concerned unsupported transport policies and three required optional protobuf.

```text
3454 passed, 7 skipped, 5 subtests passed in 329.44s (0:05:29)
```

The browser tests cover Chrome on this Mac, including narrow viewport emulation. No physical mobile, other browser engine, assistive technology, distributed server or production qualification is implied.
