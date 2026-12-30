# G5 security review of the README handbook

[ROLE: Security Reviewer] · Class M · Governance none · Enterprise and startup profiles enabled

Scope covers documentation changes in `README.md` since `a22be06d`. This is a local review of examples and claims. It grants no deployment or release approval.

## Checks

- The NATS exercise binds to loopback and assumes trusted peers. The separate directed channel requires certificate and subject controls as described in [secure NATS](../secure-nats.md). The [Web server](../../apps/maple-web/serve.mjs) also binds to loopback.
- The approval walkthrough identifies its simulated reviewer. The [Studio launcher](../../tests/studio_lab.py) generates a separate approval key and prints role credentials. The README directs operators to protect that terminal, isolate browser profiles and restrict the key to the reviewer.
- The [installer](../../tests/installation/qualify.sh) disables Docker networking. The [Job](../../tests/installation/job.json) sets a non-root identity, read-only root, resource limits, no token mount and no image pull. The guide correctly requires separate network validation on Kubernetes.
- The recovery walkthrough stops retries when the synthetic service cannot deduplicate. It keeps production qualification separate from fixture success.
- No new executable input path or dependency was added. No online package vulnerability audit ran during this offline documentation review.

## Local evidence

A pattern scan covered credential assignments, private key headers, common provider token prefixes and URL userinfo. The manifest count covers package JSON, pyproject, requirements and lock files changed since the baseline.

```text
README.md secret-pattern matches 0
outgoing README commits secret-pattern matches 0
URL hosts ['127.0.0.1', 'demo', 'example.test', 'github.com', 'img.shields.io']
```

```console
$ git diff --name-only a22be06d -- '**/package*.json' 'pyproject.toml' '**/pyproject.toml' '*requirements*' '*.lock' | wc -l
       0
```

## Findings and decision

**Low, resolved.** Both Connect and Observe previously continued after a failed temporary directory creation, potentially using absolute paths under the filesystem root. Both examples now guard `mktemp` and scope `umask 077` in a subshell. Running each block under `/bin/sh` with a failing `mktemp` function and an empty command search path produced the expected early exit.

```text
Connect mock mktemp failure status 1 stderr ''
Observe mock mktemp failure status 1 stderr ''
```

**G5 security sign-off granted for this README change.** No open security findings in scope.
