# G4 and G5 review · Web platform

Independent code, security and QA reviewers evaluated the [brief](../briefs/web-platform.md) against 281a8cf..f451439. They returned the build for corrections.

| Finding | Resolution verified at fd32c04 |
|---|---|
| Permissions wording could imply that a reader could never see a result | Clarified ownership separately from action rights in ADR 193. An owning reader may read only that principal's results. Added tests denying a peer reader and a different tenant's reader. The server checks the Core grant at issuance and pairing. |
| Failed initial storage access left sync active under an unpaired label | Reproduced by denying IndexedDB access. The portal now closes the session and disables writes. |
| Account switching left the previous input and answer visible | Disconnect clears inputs, answer and list. Tested switching directly between accounts without reloading. |

G4 and G5 passed after recheck. Security review was static. Independent QA used mocked database authentication and real browser behavior. The separate [integration run](../qa/web-platform.md) used real PostgreSQL. Additional G4 and security review passed through b609132 for offline serving and packaging. The subsequent packaging-only mode fix dc1269d passed a regression test and clean archive comparison.

The host remains responsible for authenticating people and mapping logins. Tenant checks on the server do not protect against a malicious same-origin script or someone controlling the browser profile. No authorization for public ingress or production deployment.
