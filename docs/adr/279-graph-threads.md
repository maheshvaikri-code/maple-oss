# 279 · Separate execution threads from simulation reports

Earlier reports deliberately omit fixture state. They support comparison by recorded boundary, never restoration. Use a separate private lab history for resumable executions, with server-owned checkpoints and immutable graph references. Avoid browser-supplied checkpoint bytes. Keep synthetic decisions independent of workflow approvals. No production storage or external handlers. Data governance limits checkpoint values to disposable synthetic data. Security governance requires scoped author-only actions and redacted reviewer reads.
