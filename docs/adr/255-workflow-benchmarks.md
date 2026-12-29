# 255 · Separate load and recovery measurements

Chief Architect · Phase 43. Extend the existing correctness-checked invoice and ticket fixtures. A single mixed score would conflate in-memory throughput with durable recovery. Running every width in one process would share peak memory history. Use a fresh interpreter per invoice sample and sequential balanced rounds. Bound each child to 60 seconds. Keep the paired recovery lab optional because it requires verified local binaries beyond the project lock. Keep installation and server configuration unchanged.

Measure CPU during the invoice exercise, peak resident memory over the process lifetime, and throughput inside the existing worker barrier. Check structural invariants in CI. Do not gate on absolute timings from shared runners. Retain the existing matched baseline gate for controlled environments. Fail closed on incomplete rounds. No production capacity or availability target is inferred.
