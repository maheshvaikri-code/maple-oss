# Browser networks · independent review

[Brief](../briefs/web-networks.md) · [ADR](../adr/200-web-networks.md) · [Qualification](../qa/web-networks.md)

Independent code, security and QA reviewers inspected bc7ea3f..2564591. Security passed for the local preview. Code review and QA independently found the mock’s code-point counter could overrun the SDK’s UTF-16 limit. G5 returned to G3. The targeted regression failed before 75ea4b5, then passed for both even and odd remaining character capacity. The reviewers rechecked 45c5466 and the guide and packaging change at 5991b31. All three passed for local qualification.

- Security found no outgoing secret-pattern matches. 0ca7238 excludes generated private.pem files under the application. Generate keys outside the repository. No dependencies were added.
- QA tested sign, verify, tamper, replay, consent, cancellation and browser behavior. Reproducible archive checks now require the network guide and entry declarations and exclude PEM files and desk code.
- The guide distinguishes unconditional steps from missing conditional inputs. The data owner retains exported files independently of browser state.

Selected independent outputs

```text
input and mock output lengths 16384 16384
✔ SDK packaging ignores source permissions (299.755458ms)
ℹ tests 90
ℹ pass 90
ℹ fail 0
ℹ skipped 0
```
