# G5 security review of the README refresh

**Decision — approve the documentation diff `6c9774e4..3dd6407a` and calculator update `d76dfce5`.** No security blockers found. This sign-off covers the [brief](../briefs/readme-refresh.md), [plan](../plans/readme-refresh.md) and [ADR 258](../adr/258-readme-refresh.md). It grants no deployment or publication authority.

## Trust boundaries reviewed

- The initial exchange uses synthetic input and an in-memory broker. The distributed example selects loopback. The runtime guide requires trusted peers and distinguishes correlation from authentication. The optional dashboard binds to localhost in `demo_package/web_dashboard.py` and the guide warns about unauthenticated cross-origin reads.
- Studio keeps reviewer credentials separate. Approval applies to the inspected proposal. Uncertain effects require reconciliation. Local authentication and opt-in certificate-bound RunServer access are distinguished.
- Bot documents quote exposure and treats commands as untrusted. Web restricts worker modules to trusted code. The n8n guide warns that sends forward entire items and leaves endpoint authorization to the host. Launch and demo material conveys no publication approval.
- The moved calculator parses an expression and dispatches only addition or multiplication on constants. It does not execute model text. The schema and handler limit input to 128 characters. The handler validates length before parsing and requires exact integer operands, excluding booleans.
- No new executable input path, credential, manifest, lockfile or dependency was introduced. The two logo files contain only PNG image and resolution chunks.

## Local evidence

For the initial range through `3dd6407a`, scanned the 16 changed working copies and all seven commits with Python byte patterns for private keys, common provider tokens, JWTs, literal credential assignments, bearer values and URL userinfo. Checked every path in the commit range for changes outside Markdown and PNG. Actual output follows.

```text
working copies 0 credential pattern hits
commit additions 0 credential pattern hits
non-doc paths: []
assets/MAPLE-MuseoModerno-dark.png ['IDAT', 'IEND', 'IHDR', 'pHYs']
assets/MAPLE-MuseoModerno-white.png ['IDAT', 'IEND', 'IHDR', 'pHYs']
```

`python -m pip check` in the supplied environment returned

```text
No broken requirements found.
```

That checks dependency consistency only. No network vulnerability scan ran in this offline review. No changed dependencies require advisory disposition.

## Calculator follow-up

Reviewed all additions in `d76dfce5`. The change contains no credentials. Ran the extracted Python snippet through its four assertions, including 128 and 129 characters. Replaced `ast.parse` with a failing mock for non-string and oversized inputs. Also tested a boolean on the right, a float, a function call, chained addition and exponentiation.

```text
4 calculator assertions passed
3 invalid inputs rejected before parsing
5 invalid expressions rejected
```
