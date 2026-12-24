# ADR 184 · Disposable recovery exercises
Use fresh private local PostgreSQL 17 data directories and Unix sockets.
No existing DSN, external listener, privileged network change or host
shutdown. Restrict automatic action to the controller's own processes.
A connectivity failure alone never permits promotion. Compare receipts
and replay before opening work. Require a fresh replica on the new timeline.
No runtime API change. Security boundary reviewed at G1 with no exceptions.
