# Workflow Time Travel · Class L

The procurement lab limits investigators to one fixture. Support general MAPLE workflows, historical imports, selectable model runs, shared history across hosts and lifecycle management. Preserve the existing inspection-only replay contract. Measure against the [LangGraph time travel guide](https://docs.langchain.com/oss/python/langgraph/use-time-travel) and [checkpoint model](https://docs.langchain.com/oss/python/langgraph/persistence).

1. Run two unrelated workflows. Inspect any retained checkpoint without invoking code. Rerun successors, change data or routing, preserve parent and sibling histories and exercise interruption and nested branching.
2. Substitute a host-approved model only on new work. Verify call counts, failures and zero calls on inspection or identical retry.
3. Use one PostgreSQL journal from independent clients. Race identical and conflicting requests, reopen after restart, reject tenant crossing and keep ambiguous execution from running twice.
4. Import explicitly sanitized exported history without opening a production database. Validate source, integrity, shape, size and provenance. Never execute imported data as code.
5. Apply age-based reversible archive, hold, restore and audit. Retain immutable lineage. Test rollback and protect archived evidence from active queries.
6. Publish a reproducible capability matrix documenting differences. No general superiority claim without comparative evidence.

No production writes, deletion, cloud services, public release, browser SDK change or implicit authorization for side effects. The original Studio profile remains confined to its synthetic lab.
