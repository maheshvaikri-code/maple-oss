# Phase 5 · local browser inference

24 December 2026 · [Operator guide](../../apps/maple-web/PLATFORM.md#browser-native-inference) · [Review](../reviews/web-inference.md)

## Evaluation

The versioned first-party centroid model uses 36 synthetic examples. The initial score of 20/24 prompted removal of generic support words and a stricter abstention rule. The retained regression set scored 21/24 against a constant majority baseline of 8/24. A separate synthetic held-out set scored 17/18 against 6/18. The model abstains for several unknown or mixed intents. Both browser engines returned the same label for each of the 42 examples. These numbers measure this fixture only. They do not establish real-world accuracy, production suitability or hardware acceleration.

Chrome ran both compute paths, including an explicit GPU request and an explicit WebAssembly request. Simulated GPU unavailability triggered the local fallback only in automatic mode. Tests also covered bad dimensions, invalid numbers, interrupted module loading, cancellation before launch, snapshot consistency, accessor rejection, deadline and GPU resource cleanup, worker policy, and mobile width. The browser received local assets only.

## Verification

The source candidate 5ffec04 was rebuilt from a clean Git archive with the offline npm cache. The private archive matched the worktree build byte for byte. A new consumer installed the archive locally and compiled calls to both APIs with strict TypeScript. A private PostgreSQL cluster backed the Web tests and was stopped after the run. The three-host run separately qualified the previously completed platform at 6cd2698. No repository-wide Python regression was rerun for these browser-only changes.

```text
SDK archives identical
ℹ tests 49
ℹ suites 0
ℹ pass 49
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 335.929875
Ran 28 tests in 0.405s

OK
Chrome automatic backend webgpu WebGPU parity true
regressionV1 21 of 24 correct both engines matched
heldOutV2 17 of 18 correct both engines matched
Chrome passed local model, abstention, cancellation, worker CSP and no network calls beyond local assets.
Core accepted 3 task/result pairs and 4 Observe events. Replay added 0.
Chrome passed: real workers, no match, save/reload/restore, clear, export, tie, abort, mobile layout and local requests.
Outbox Chrome passed: validation, isolation, replay, concurrent tabs, capacity, tamper rejection
Chrome passed: local guide, rejected token, Python Bot, token privacy and disabled model without fallback.
MV3 passed: toolbar grant, keyboard read, unchanged demo, reset, invalid data, safe text, exact URL, no requests
Processed
Processed
Chrome passed local agents, offline replay after lost acknowledgement, scoped sessions, both Core workflows and page-close recovery.
Consumer type check passed
found 0 vulnerabilities
```

As a separate smoke check the operator's local SnapLLM server listed qwen3-8b and returned HTTP 200 and the label “access” for a synthetic password-reset request. It reported 45 prompt tokens and five completion tokens. No classifier request used SnapLLM. No model server settings changed.
