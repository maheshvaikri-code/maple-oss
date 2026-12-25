# Browser Observe retrospective · 24 December 2026

The page-local feature passed the [Web qualification](../qa/web-observe.md). The same comparison ID joined the browser trace to four Core events. Keep the separate history format so a download cannot be mistaken for a Core ingestion batch.

Two defects escaped isolated component checks. A fixed Bot launcher covered the last control on narrow screens. Width and keyboard assertions alone missed the overlap because neither exercised pointer hit testing. Keep the bottom-of-page click trial in tests/observe.mjs. A missing container also broke initialization because the fallback used the same missing target. Keep the stripped-host test and run it alongside runtime fault injection.

For future platform trials, provision test roles through the existing database driver when the PostgreSQL bundle only ships server tools. This avoids an extra command-line dependency.

This handoff remains local. Production retention, remote collection and trusted audit signing would need separate design and authorization.
