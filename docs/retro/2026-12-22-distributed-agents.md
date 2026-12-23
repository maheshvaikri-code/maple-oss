# Distributed agents · 2026-12-22

Project Reviewer sign-off for the local change. The five criteria have
[offline, live and cluster evidence](../qa/distributed-agents.md). No
external release or physical multi-host test took place.

An initial successful exchange hid a startup race. The requester discovered
the worker, but the worker could miss the earlier beacon from the requester.
The broker then dead-lettered the response. Ordinary startup timing left
the order to chance because the original transport tests had only verified
one-way delivery. The new live test flushes the first beacon before worker
startup and checks for a single invocation.

A source-inspection guard read a neighboring function when line numbers
changed during pytest. Keep source stable during the full run. The clock
guard caught a real convention violation and remains unchanged.
