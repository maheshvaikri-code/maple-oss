# Time Travel local preview · Phases 58–65

**Disposition** — Local checkout only. Public release remains closed. The [brief](../briefs/time-travel.md) and [decision](../adr/265-time-travel.md) limit this preview to synthetic evidence and offline simulations.

- The [guide](../time-travel.md) and [unreleased changelog](../../CHANGELOG.md) describe the opt-in Python module and private Studio profile. Existing durable tables and the browser SDK remain unchanged.
- The [test record](../qa/time-travel.md) and [security assessment](../qa/time-travel-security.md) apply only to the disposable lab. The debugger needs the repository checkout. Launch it from a private terminal. Keep the key out of logs.
- A local wheel build kept the current version for inspection only. A future public release should increment the Python minor version for the additive API. No tag, registry upload, deployment or SDK publication is authorized here.
- Stop by pressing Enter in the launcher. The listener, key and lab database expire together. No existing database requires a downgrade. Continue using the previous Studio profiles without starting this launcher.

Before any public release, obtain explicit authorization, confirm versioning, repeat all gates on the release commit, check dependency advisories with a current feed and verify the packaged artifact in a clean environment. The local preview establishes no production failover, throughput or retention guarantee.
