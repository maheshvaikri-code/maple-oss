# Web inference review

The independent G4 and G5 reviews returned 940c0bf for two corrections. A delayed first module request could outlive the deadline or ignore cancellation. A maximum-size decimal model overflowed the worker's 16 KiB JSON limit. Commit 21f3127 applied a deadline and abort handler before import and encoded the bounded doubles in a compact representation. The previous regression returned “overdue”. Chrome now observes both TimeoutError and AbortError before the delayed import resolves. All eight maximum-width rows pass the decimal test.

Independent G4, G5 QA and static security reviewers passed the revised implementation at 21f3127. A nonblocking recommendation on accessor properties was reproduced with a failing test and addressed in 20929d2. The subsequent clean build includes that test. WebAssembly compilation permission is confined to the fixed worker response. No new dependency, remote fallback or external action.

[Browser results](../qa/web-inference.md) and [site results](../qa/web-site-trial.md) cover separate builds and different claims.
