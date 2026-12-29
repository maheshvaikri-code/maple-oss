# Phase 4 · Secrets and dependency checks

[Phase 42](evidence-verification.md) binds the lock inventory, package pair, license, notice and enterprise manifest to a revision and run. The build job rehearses verification with temporary test keys.

Use a clean, trusted checkout with full Git history. Run from the repository root with Python 3.12. The source scan and lock inventory use the standard library and Git. Check uncommitted work separately before committing. The scanner reads Git objects, so unstaged and staged changes are outside its view.

```sh
python tools/check_secrets.py
python tools/check_secrets.py --base "$(git rev-parse main)"
python tools/lock_inventory.py > inventory.json
```

Use a trusted base commit. The second command covers HEAD and every commit reachable from HEAD outside the base history, including material later removed. The [security job](../.github/workflows/security.yml) uses the PR base or previous push SHA. Its weekly run checks the current snapshot. A missing base, invalid SHA, shallow range or blob larger than 32 MiB stops the range check. Fetch complete history and verify the comparison point before retrying. A newly created branch with an all-zero previous SHA requires a separate valid comparison.

## What passes

| Check | Required result |
|---|---|
| [Git objects](../tools/check_secrets.py) | No matching credential pattern in commit metadata, tracked names or blob bytes. Identical blobs are scanned once. |
| [Inventory](../tools/lock_inventory.py) | Nonempty Python qualification pins and flat Web v3 pins. The Web root matches package.json. Registry tarball URLs and SHA-512 metadata use the supported format. |
| [Web audit](../tools/check_web_audit.py) | npm finishes within 120 seconds. Its v2 report includes development packages, matches the locked dependency count and contains zero findings at every level. Project .npmrc files and an alternate Web npm-shrinkwrap.json are refused, including dangling links. |
| [Python evidence](../tools/check_python_reports.py) | Strict pip-audit covers the noneditable installed package list. Bandit covers the maple Python tree without scanner errors or findings above low severity. |
| [Distribution scan](../tools/check_distributions.py) | Exactly one wheel and one tar.gz source archive in dist. No links or matching credential patterns. Each archive permits 16 MiB compressed, 64 MiB expanded and 10,000 entries. |

The inventory is a deterministic CycloneDX 1.5 JSON document with lock SHA-256 digests and component package URLs. Each input file is limited to 4 MiB. The current parser supports numeric Python pins and exact three-part Web versions, including transitive references. A new lock format requires review. The inventory describes tools/durable-ci.lock and apps/maple-web/package-lock.json. It does not verify downloaded bytes, capture every optional environment or prove build provenance. The security job retains this inventory for seven days. Treat it as dependency data, not a passing advisory result.

Run the following distribution check in a clean build environment with build and its backend dependencies available. CI, release and publish call the same check before upload.

```sh
python -m build
python -m tools.check_distributions
```

The scans recognize selected private key headers, GitHub, AWS, Google, Slack, Stripe, npm, PyPI and provider token formats. The exact AWS documentation example in the state-plane fixture is excluded. Unrecognized formats, generic passwords, encrypted content, nested compressed payloads and submodule contents need separate controls. Maintain platform secret scanning, review workflow changes independently and protect the required checks on the host.

## Operate the checks

1. For each PR and before release, require a successful security job on the exact revision. Refresh advisory evidence after dependency changes and before promotion. A weekly result alone is insufficient. Run network checks only on an approved runner with trusted registry configuration. npm audit submits package names and versions. pip-audit queries package advisories.
2. A scan exit of 1 on Git or distributions means a potential credential. Exit 2 means incomplete. Stop promotion in either case. Use the object ID privately to locate the affected material. Never paste a credential, session URL, source excerpt or raw scanner report into a ticket.
3. For suspected exposure, revoke and replace the credential at its issuer. Invalidate dependent sessions, check prior access and verify that the old credential fails while the replacement works only in its assigned scope. Use [Connect's Vault integration](connect-phase8.md) for per-call retrieval where configured. Issuance, renewal and access policy remain operator responsibilities.
4. Document the affected revision, detection time, owner and remediation evidence. Obtain approval before rewriting history or removing published artifacts. A later deletion leaves earlier commits in scope.
5. For dependency findings, inspect private reports, update constraints and locks together and repeat checks. For scanner failure, restore the tool or registry connection and regenerate evidence. Keep releases blocked if required evidence is missing. If a change must be rolled back, restore the previous reviewed dependencies and controls together, then rescan.

See [ADR 222](adr/222-supply-chain.md) for the trust boundaries.
