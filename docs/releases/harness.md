# Harness local evaluation build

[Guide](../harness.md) · [Qualification](../qa/harness.md) · [ADR-173](../adr/173-maple-harness.md)

Use the local development version 2.3.0.dev0+g followed by the short
source revision in a temporary build copy. No project version change,
dependency addition, public tag, upload, remote merge or deployment.

## Distribution checks

- Build a wheel and source distribution from committed files. Include
  the commit archive, recovery demo, guides, test evidence and SHA-256
  manifest in the local ZIP.
- Verify the archive outside the checkout. Run the offline suite without
  the durable driver. Install the extra in a clean environment for the
  ticket demo and isolated crash drill. Execute the Python guide example.
- Restrict use to trusted tool code and synthetic drill data. Retain
  controlled access to the private labs. Hosted CI, independent physical
  hosts and the release-only 24-hour test remain outside this preview.

To roll back, return to the previous local wheel in a separate environment.
Harness has no persistent SDK state and requires no database migration.
Keep any unresolved durable workflow paused and follow the
[existing recovery controls](../durable-runtime.md).
