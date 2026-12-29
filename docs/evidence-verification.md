# Phase 42 · Verify build evidence offline

Use these tools in a trusted, stable MAPLE checkout with Python 3.12. Review and protect the checkout, verifier and dependencies before inspecting builds. Run from the repository root. Never run scripts from an untrusted source archive.

## Rehearse with disposable keys

Start with a clean checkout, a fresh build environment with the project's build tools and its existing cryptography dependency, and no existing dist directory. The demonstration needs no remote signer. Building with default Python build isolation may require a prepared package cache or registry access. The trial itself uses local data only.

~~~sh
python -m build
python -m tools.check_distributions
revision=$(git rev-parse HEAD)
python -m tools.evidence_trial "$revision" rehearsal-1
~~~

The trial requires the exact wheel and tar.gz pair in dist. Any extra entry, including a build tool's hidden ignore file, prevents qualification. Stage only the two archives in a clean build workspace. Keep earlier packages for investigation according to your retention policy.

A successful rehearsal prints one line.

~~~json
{"negative_checks":3,"release_ready":false,"verified":true}
~~~

The trial signs with an ephemeral Ed25519 test key. It launches separate verifier processes for a matching case and three refusals. A wrong public key, a changed signature and an unexpected run must all fail. The test key never leaves the signing process. The CI build runs the same trial before installing the wheel and uploading artifacts. The PR revision in CI is the checked-out test merge SHA. Use the actual checked-out commit when comparing runs.

## Verify an independently signed statement

Use the full lowercase 40-character Git revision and a unique run identifier from an independent trusted record. The run identifier contains 1–64 ASCII letters, digits, underscores or hyphens. An operator must check that the supplied revision describes the trusted checkout. Labels are supplied by the caller. The tools cannot prove the source of a label.

~~~sh
python -m tools.evidence_statement "$revision" "$run" > "$private/statement.json"
~~~

Use a private directory outside the build and a new output filename. Check exit status before handing the exact bytes to a separate signing authority. The statement contains compact sorted JSON without a trailing newline. The signer should independently review the inputs and sign the exact bytes with Ed25519. No private-key import or signing service is included.

On the verification host, obtain the trusted public key from a separate approved source. Use the same protected checkout, archive pair, revision, run and installation metadata mode. Supply the 32-byte public key as 64 lowercase hex characters and the detached 64-byte signature as exactly 128 lowercase hex characters on standard input, without a newline.

~~~sh
python -m tools.verify_evidence "$revision" "$run" "$public_hex" < "$private/signature.hex"
~~~

The verifier reconstructs the signed statement from local inputs. It does not trust a submitted digest list or a key packaged with the evidence. On failure stop the handoff, keep the original inputs private and compare the expected job identity, checkout, lockfiles, build pair and trusted signer. Never replace the trusted key or run ID with values from a rejected bundle. Reject previously consumed runs in the external approval system. This verifier does not maintain a replay ledger or key revocation service.

~~~mermaid
sequenceDiagram
    participant B as Trusted build host
    participant S as Separate signer
    participant V as Verifier
    participant T as Independent trust source
    B->>S: Canonical statement and review inputs
    S->>V: Detached signature
    T->>V: Expected revision, run and public key
    V->>V: Recompute package, lock and enterprise evidence
    V->>V: Verify signature over exact local statement
    V-->>V: Return verification result only
~~~

## Control evidence and limits

| Evidence | What the reviewer can check | Remaining responsibility |
| --- | --- | --- |
| Wheel and source SHA-256 | Both exact artifacts match the signed build. Compare packaged runtime files to the checkout and verify wheel RECORD. | Establish trusted build provenance, reproducibility and release custody independently. |
| License and notice SHA-256 | Packaged copies match the checkout. | Review third-party obligations and licensing separately. |
| CycloneDX inventory SHA-256 | Recompute the [qualification lock inventory](supply-chain.md) for Python and Web. | This inventory excludes unpinned runtime environments. Keep the separate vulnerability checks. |
| Enterprise manifest SHA-256 | Recompute installation metadata mode, three connector declarations and a fixed no-op graph. | This covers synthetic fixtures. It excludes customer workflows and hosted CI outcomes. |
| Revision, run and trusted public key | Reject verification under a different identity or run. | A signer and verifier in one CI job share a trust boundary. Production requires independent key custody and freshness controls. |

The source archive must match pyproject.toml, setup.py, MANIFEST.in and VERSION byte for byte. The complete archive digest covers documentation and other files outside these comparisons. The verifier does not independently compare every document or generated file to the checkout.

The installation metadata check distinguishes a source-only checkout from a matching distribution. Generated egg-info can change this mode. Use the same mode on both hosts. The control mapping is engineering evidence only. It confers no compliance certification, deployment approval or release permission.

To withdraw the trial, revert the CI step and its source tools together through review. Existing secret scans, dependency audits, package checks and release policies remain in force. See the [verification record](qa/evidence-verification.md).
