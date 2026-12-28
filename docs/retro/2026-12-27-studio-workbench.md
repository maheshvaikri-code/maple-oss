# Workbench retrospective

The first full run failed because the disposable PostgreSQL socket directory inherited mode 0755. MAPLE correctly refused that path. Setting owner-only permissions before starting a fresh cluster restored the test environment. The operator authorization checks stayed intact.

The independent browser review detected that a well-authorized session was being discarded after a refused second credential. The revised response distinguishes an authenticated refusal, and the regression now enters an invalid approval key followed by a valid key. Refresh retains the selected queue.

Future work should prioritize independent human custody, verified tenant-to-source bindings, older-history performance under enterprise workload, bounded per-run trace correlation, and the separate authorization needed to connect actual plugin and provider inventory. The UI must distinguish an offline check from a live operation. No policy exception was taken.
