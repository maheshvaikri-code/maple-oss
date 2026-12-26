# 217 · Preserve workflow history across application rollback

Use the actual branch base 7783d26 and an isolated local PostgreSQL cluster. Keep the existing schema on rollback. A database restore could erase receipts or re-enable a spent approval. Rolling back clients leaves data in place. Drain guarded runs first, fence effects and retain compatible operators to reconcile exceptions. Never route a guarded request through an older unguarded worker.

The laboratory uses synthetic fixtures and disposable logins. Separate processes share the database authority. No application contract or privilege expansion. Do not test against customer or production stores. Treat browser workspace files and durable state as sensitive.
