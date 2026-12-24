# Main integration verdict · PR 28

Class L · December 24, 2026 · Release Manager

The owner requested publication of all branches and integration into main
after CI success. The subsequent instruction removed the hosted Python
3.8 and 3.9 lanes and requested separate PRs for pending pushes. No release
tag, deployment or change of package compatibility is authorized here.

## Scope

Compare b693e53 to f0f3907671ca6ea52dcc059f4aa54b0daad803d1.
[PR 29](https://github.com/maheshvaikri-code/maple-oss/pull/29) covers
the NATS branch. [PR 30](https://github.com/maheshvaikri-code/maple-oss/pull/30)
covers the runtime and license migration. [PR 28](https://github.com/maheshvaikri-code/maple-oss/pull/28)
carries the combined history including both tips. The earlier workflow
branch was already in main. The development throughput claim had been
removed. The qualification snapshot was verified against the pre-license
runtime. The dependency branch's two Python 3.11 input files were retained
and its generated pins refreshed after an audit reported 19 findings in
four packages. The new audit reported no known vulnerabilities.

The first CI run could not provision two interpreters on Ubuntu 26.04.
The owner explicitly requested their removal. Windows also exposed a
fixture comparing Linux paths with host separators. The corrected fixture
requires all four probes and the specific mismatched-version refusals.
The hosted matrix now tests Python 3.10 and 3.11 on Ubuntu and 3.12 on
Ubuntu, Windows and macOS. Its contract test failed before the workflow
change and passed afterward. The NATS branch reused the runtime type fix.
Merging that commit produced no change to the integrated tree. The only
subsequent change through f0f3907 was a comment in pyproject.toml.

## Independent decisions

| Member | Decision | Record |
| --- | --- | --- |
| Code reviewer | APPROVE | [Code review](../reviews/main-integration.md) |
| Security reviewer | SIGN-OFF | [Security review](../qa/main-integration-security.md) |
| QA engineer | PASS | [Verification](../qa/main-integration.md) |
| Project reviewer | SIGN-OFF | [Scope](../reviews/main-integration-scope.md) |

No regulated processing or customer data is in scope. The license
migration received [separate compliance review](../qa/apache-adoption-independent.md).
No open blocker, major finding or veto. No waiver of a failing check.

## Decision

Unanimous approval for source integration, conditional on successful
hosted checks on the final PR heads. The council records themselves add
documentation only. Require the tested integration history to contain all
source tips and the current main before advancing the branch. Preserve
existing branch history. Release promotion remains separate.
