# Offline comparison controls · 24 December 2026

The local milestone delivered one confirmed action and retained read-only review. The [lab record](../qa/web-actions.md) covers the build, failure evidence, recovery and limitations. The served app also matched the archive build.

Three independent reviews caught an expiry defect after the first green Chromium run. We tested two clocks at confirmation but carried only wall time across the browser boundary. The destination recomputed the remaining lifetime, so a slow wall clock extended the authorization. The original plan specified a wall expiry in the permit and omitted the monotonic cutoff. The implementation now carries both. Keep the skew and delayed lookup cases in tests/action-policy.test.mjs for future changes to that contract.

The PostgreSQL guard rejected the second temporary directory because a nested mkdir inherited 0755. Use mktemp -d or mkdir -m 700 for the actual socket parent in future validation scripts. Keep owner and permission checks enabled.

The popup tab harness tested permissions and behavior. Native toolbar layout and assistive technology still need manual evaluation before a broader release. No release, production or permanent browser access was requested.
