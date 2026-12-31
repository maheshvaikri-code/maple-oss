# MAPLE Agents · private local handoff

Use the [SDK walkthrough](../agents.md) and [qualification record](../qa/agents-126.md) for the approved synthetic scope. The Studio preview runs from the checkout. It is separate from the Python wheel. No package was published, tagged or deployed.

The local wheel at `dist/agents-126/maple_oss-2.2.0-py3-none-any.whl` has SHA-256 `4ff8673346d39b560bf2fbe60dbfe2b741336c326d561f1df4e449ebb4b39e3f`. The directory is ignored by Git. The wheel uses the existing project version. Rebuild from the checkout for other machines. Verify the import location in a clean environment to avoid selecting an older installation.

To back out, close the disposable Studio server and restore the prior application checkout and Python environment together. The pre-feature commit is `16012c80`. Stop referencing maple.agents before rollback. No migration of existing Harness journals or Core schemas is required. Retain any application-created memory and quota databases under host policy. Do not reset admission counters to retry a failed operation.

Before any public release, separately review distribution metadata and API compatibility, refresh advisory information and qualify target platforms. Live provider or external tool access requires a separate authorization boundary.
