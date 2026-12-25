# Private browser integrations · independent gates

[Brief](../briefs/web-live.md) · [Decision](../adr/201-private-web-integrations.md) · [Results](../qa/web-live.md)

G4 code review returned 3f11b61 to engineering. An invalid MCP initialize request received HTTP 200 and a session. Auto-focus on Allow once risked approving by holding Enter. Security independently identified the focus risk. Regression probes reproduced both validation and focus failures before the fixes.

```text
200 !== 400
false !== true
```

265d95f checks the narrow initialize schema before allocating a session. 77d2030 moves focus to the status text. Chrome presses Enter repeatedly at both decisions. The independent code reviewer rechecked 77d2030 with Qwen off, including a malformed client probe. The security reviewer passed the revised code including direct loopback relay 64bde50. G5 QA independently passed 105 tests and the Qwen-enabled Chrome run. The scripted cancel uses a pending intercepted browser request. A separate live stream probe verified upstream HTTP cancellation.

The CISO, Head of Data and Head of AI reviewed 3ec2261 through 6e59ece and co-signed ADR 201 for a trusted, disposable local lab only. No new dependency, credentials in the package, extension grant, remote publication or production claim.
