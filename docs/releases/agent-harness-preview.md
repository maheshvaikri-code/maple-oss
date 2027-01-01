# Agent Harness local preview · 30 December 2026

[Project review](../reviews/agent-harness-scope.md) signs off on the approved local development scope. The [qualification record](../qa/agent-harness.md) lists tests, skips and limitations. Follow the [guide](../agent-harness.md) for the opt-in SDK and Studio. The existing Core version was used for local wheel testing. There is no external release or version change.

- Verified the local wheel in a separate target directory and ran the Python example outside the source tree.
- Ran the interactive Studio startup and shutdown and the Chrome profile against a real disposable journal.
- Retained the old test harness commands. The browser SDK versions and extension permissions remain unchanged.
- Stop the lab from its terminal. Closing the lab discards the SQLite file. Preserve a private host-owned journal for diagnosis if an operation is uncertain. Never replay an in-flight effect on another installation.
- To withdraw the profile, stop its launcher and restore the prior checkout in a clean environment. Do not open a newer journal under changed policy or code.

Any later distribution requires exact-candidate qualification, version review and explicit publication approval. Multi-host operation, provider credentials, untrusted code and arbitrary shell commands have no clearance here.
