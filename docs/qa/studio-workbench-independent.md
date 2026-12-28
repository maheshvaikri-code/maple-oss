# Independent G5 workbench verification

QA Engineer, 27 December 2026. Focused pass for 8bdcae3..f24bedc on macOS with Python 3.12.16, disposable PostgreSQL and the repository's Playwright with Chrome. Full regression and security sign-off are separate.

| Check | Observed |
| --- | --- |
| Tenant and run visibility | Northstar and procurement appeared in Workbench. History tests covered pagination, redaction and mismatched scopes. Switching to Connect before an outstanding history response finished preserved Connect. |
| Evals and Observe | The drill found 95.00%, supplier-screening and 1380 tokens. An additional Enter activation of By workflow retained button focus. A malformed Web report was rejected. |
| Connect and mailbox | Telegram and WhatsApp searches filtered each other out. An unmatched query showed 0 of 195 operations. The address separator encoded as %23. |
| Recovery and offline tools | Matching evidence passed and changing a digest immediately cleared the result. Incorrect pins failed comparison. Tool order mismatch, zero simulation budget and five Harness cases behaved as expected. |
| Disposable approval | Author review and reviewer sandbox requests returned 403. The reviewer session key alone failed. Independent approval succeeded once. Replay and uncertain-effect approval returned 409. The uncertain run remained in the queue. |
| Responsive layout | Inspected light and dark screenshot samples across 390, 640, 1280 and 1440 CSS pixels. The drill checked horizontal overflow at every width in both themes with reduced motion. A 640px viewport approximates reflow at 200% on 1280px. Native browser zoom was not measured. |

## Execution evidence

`python -m tools.design_references` and `node apps/maple-web/tests/studio-workbench.mjs` with MAPLE_STUDIO_SHOTS directed to temporary storage produced

```text
26 design references verified
Workbench passed with independent approval, replay refusal, uncertain effects, history, graph, Harness, Connect and mailbox.
```

An additional in-memory variant intercepted one history request after approval, returned HTTP 503 and activated Retry history with Enter.

```text
503 -> keyboard retry -> empty approval queue
Workbench passed with independent approval, replay refusal, uncertain effects, history, graph, Harness, Connect and mailbox.
```

Initial Python run without the PostgreSQL test flag produced

```text
======================== 50 passed, 2 skipped in 5.93s =========================
```

`MAPLE_TEST_POSTGRES=1 python -m pytest -q -rs --no-cov tests/test_studio_{approval,history,sandbox,telemetry,workbench}.py` enabled both skipped history tests.

```text
============================== 52 passed in 2.21s ==============================
```

No product defect reproduced within this scope. The browser drill monitored off-origin requests and page exceptions. No provider or production integration was exercised.
