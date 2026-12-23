# Durable lease recovery drill · 2026-12-23

[Ownership target](../plans/durable-runtime.md) · [Executable probe](../../benchmarks/durable_failover.py)

Run as the schema owner with the durable extra and an installed schema in
a disposable private lab. Set `MAPLE_PG_USER`, `MAPLE_PG_DATABASE` and
`MAPLE_PG_SOCKET` to that lab and leave `MAPLE_PG_HOST` unset. Each invocation
creates two unique workspaces and retains their definitions, grants and runs.

```sh
MAPLE_TEST_POSTGRES=1 python -m benchmarks.durable_failover
```

## Method

For each process count one simulated owner claims 100 keyed single-step
runs and stops renewing each 15-second lease immediately after acknowledgement.
The original registration stays valid for 120 seconds. Independent spawned
Python processes each run a DurableWorker and poll every 100 ms when idle.
The harness checks distinct process IDs, with work divided as evenly as possible.

Recovery time runs from each initial claim response to entry into its
replacement handler on the same host's monotonic clock. The 99th sorted
sample must be at most 30 seconds. A separate check rejects starts less than
15 seconds from the initial claim **request** to allow for response latency.
The batch has a 60-second recovery deadline from before the first claim.

While the replacement holds the task, its handler opens fresh connections
using the original registration and generation to try both renewal and
completion. Both must return `STALE_LEASE`. Each replacement returns the
original task ID as its effect key. The harness checks the exact set of
recovered IDs and reads the expected result for every receipt.

The batches simulate lease loss by withholding heartbeats. They measure
correlated recoveries on one host with a shared database login. Actual
network partitions, machine failures, independent crash trials, provider
effects and database failover remain outside this drill.

## Local evidence

Working tree based on `4a71c85`, Darwin arm64, Apple M6, 16 GiB RAM,
Python 3.12.16, pg8000 1.31.8, PostgreSQL 17.12 over a Unix socket.
The initial database size was 28,325,555 bytes. PostgreSQL reported
`fsync`, `synchronous_commit` and `full_page_writes` all on. Inputs were
the strings 0 through 99 with no random workload seed.

The first run measured p99 of 15.584927 s and 15.084140 s with two and
eight processes respectively. The second run added the premature start
check. Its raw JSON follows.

| Processes | Recovered | p99 seconds | Stale renewals denied | Stale completions denied |
| --- | --- | --- | --- | --- |
| 2 | 100/100 | 15.441939 | 100 | 100 |
| 8 | 100/100 | 15.227535 | 100 | 100 |

```jsonl
{"workspace": "failover_9e04dd98334542e6b9da41ac95c64fc1", "workers": 2, "stale_renewals_denied": 100, "stale_completions_denied": 100, "p99_seconds": 15.441939, "recovery_ms": [15066.286, 15066.369, 15088.078, 15090.1, 15099.692, 15101.682, 15107.945, 15111.313, 15114.181, 15116.512, 15119.355, 15121.461, 15125.511, 15127.67, 15130.951, 15132.981, 15136.403, 15138.398, 15142.965, 15145.021, 15147.308, 15149.685, 15152.536, 15154.592, 15158.808, 15161.07, 15164.34, 15166.616, 15169.75, 15171.85, 15176.073, 15178.409, 15180.661, 15183.601, 15185.5, 15187.817, 15191.208, 15193.694, 15196.951, 15199.093, 15202.406, 15204.532, 15208.609, 15211.0, 15215.027, 15217.069, 15219.018, 15221.333, 15224.836, 15226.279, 15230.406, 15232.523, 15235.86, 15237.97, 15241.215, 15243.164, 15247.173, 15249.03, 15251.242, 15254.404, 15256.314, 15258.046, 15262.581, 15263.933, 15267.911, 15269.336, 15273.109, 15274.406, 15279.007, 15281.118, 15284.538, 15286.616, 15288.211, 15290.57, 15293.89, 15296.468, 15301.453, 15307.916, 15314.08, 15321.425, 15327.621, 15333.868, 15340.142, 15347.674, 15353.715, 15358.689, 15365.617, 15371.984, 15375.813, 15382.828, 15390.316, 15396.423, 15402.451, 15408.603, 15416.336, 15422.719, 15429.22, 15436.403, 15441.939, 15447.803]}
{"workspace": "failover_2fa040c1b6704fcda184844e095eea0c", "workers": 8, "stale_renewals_denied": 100, "stale_completions_denied": 100, "p99_seconds": 15.227535, "recovery_ms": [15083.48, 15084.284, 15085.988, 15086.394, 15089.161, 15091.338, 15093.698, 15094.805, 15098.452, 15098.455, 15099.43, 15100.267, 15101.191, 15102.138, 15102.175, 15102.322, 15103.353, 15103.497, 15103.944, 15104.102, 15104.193, 15104.378, 15104.584, 15105.078, 15105.268, 15105.288, 15105.507, 15105.78, 15106.332, 15106.366, 15106.476, 15106.714, 15106.86, 15106.952, 15107.091, 15107.493, 15107.761, 15107.848, 15108.132, 15108.154, 15108.186, 15108.287, 15108.779, 15109.011, 15109.098, 15109.36, 15109.396, 15109.664, 15109.986, 15110.057, 15110.346, 15111.262, 15111.528, 15111.678, 15111.827, 15111.9, 15111.903, 15112.01, 15112.232, 15112.814, 15112.82, 15112.9, 15113.594, 15113.739, 15113.758, 15114.205, 15114.846, 15115.013, 15115.052, 15115.165, 15115.938, 15116.23, 15116.721, 15117.136, 15117.224, 15118.848, 15119.693, 15122.048, 15167.645, 15174.499, 15176.132, 15181.766, 15182.978, 15184.568, 15186.401, 15188.022, 15192.157, 15192.341, 15197.478, 15198.305, 15202.462, 15203.345, 15208.893, 15209.434, 15213.772, 15215.231, 15218.958, 15219.529, 15227.535, 15234.263]}
```

Both invocations exited 0. Separate refusal probes with
`MAPLE_TEST_POSTGRES=0` and with `MAPLE_PG_HOST=localhost` each exited 1
and printed the following final traceback line.

```text
maple.durable.db.DurableError: LOCAL_TEST_DATABASE_REQUIRED
```

Black, isort, Flake8 (88 columns) and mypy (`--follow-imports=silent`)
checked the benchmark. The first default Flake8 invocation used 79 columns
and reported five E501 violations. The heading was shortened and the
repository's 88-column lint setting used for the final check.
