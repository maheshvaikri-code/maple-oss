# Observe Enterprise · local milestone retrospective

Reuse of Core's signed transport and ledger let us exercise replay across tools. A new download went through sign-web, collect, Core export and collect again. Operator guide smoke test output

```text
{"signed": 4}
{"added": 4}
{"exported": 4}
{"added": 0}
```

Keep the short-retention case in the dashboard suite. The initial login design offered a window choice only after a successful query. It implicitly assumed a two-day baseline, so a valid tenant could never recover from a shorter retention policy. Expose query choices before their first use.

The initial session check inherited a dictionary lookup idiom. It did not satisfy the constant-time comparison standard. Keep the full-candidate check across both authentication passes and the separate wall-clock and monotonic expiry checks. Verify both clocks in deterministic lifetime tests.

The side-by-side trial used one Mac and synthetic producers. Signed batches do not encrypt files or identify the original browser operator. A future hosted collector would require a separate access, retention and transport decision.
