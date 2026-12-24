# Persistent pools retrospective · December 23

Class L, G0–G7 for private Mac evaluation. [Review](../reviews/agent-pools.md)
and [evidence](../qa/agent-pools.md) retain the failed probe and correction.

Registration alone did not guarantee thread capacity. The executor starts
threads lazily, the first submission could poll immediately, and the
original fault tests injected only registration failures. A full regression
therefore missed a partial-start claim. The new test forces a later thread
launch failure, verifies zero polls and checks withdrawal. Keep that test
in the lifecycle suite. For future executors require a fault at each
acquisition boundary in the test plan.

Keep installed-wheel tests separate from checkout tests. A default cache
lacked pg8000. The final offline test used a fresh environment and pinned
bundled Mac wheels. Verify matching Linux wheelhouses independently before
site work. No change to doctrine or CI was made.
