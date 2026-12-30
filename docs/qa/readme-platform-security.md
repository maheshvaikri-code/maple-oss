# Platform README security review

**G5 approved for the README diff against `b4c3e1e2`.** No blocking security findings.

The architecture assigns tool exposure to the host. Recovery guidance calls for reconciliation after uncertain writes. The ecosystem and roadmap distinguish packaged Core from private previews. Enterprise qualification retains `"release_ready": false` and lists outstanding production gates. The issue guidance asks readers to remove credentials and customer data.

Local credential-pattern checks found no matches for private keys, AWS access key IDs, GitHub or model tokens, or URLs with embedded credentials. No outgoing README commits appeared in `git log b4c3e1e2..HEAD -- README.md`. Comparing fenced examples by language and body gave the following result.

```text
Non-Mermaid labeled fences: 13 unchanged: True
```

No runtime input paths or dependencies changed. No package audit was run for this documentation review.
