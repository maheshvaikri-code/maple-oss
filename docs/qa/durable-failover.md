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

## Connection loss with separate worker processes

The two-socket checks extend the [single-process drill](durable-partition.md).
Run each command as an unprivileged user from the checkout with the durable
extra installed and PostgreSQL 17 initdb, pg_ctl and postgres on PATH.
No application DSN is read in these modes. Each worker count gets a fresh,
private Unix-only database under /tmp. The stopped lab retains the data,
server log, fault sockets and synchronization files. Keep it private.

```sh
python -m benchmarks.durable_failover --partition
python -m benchmarks.durable_failover --independent 2
python -m benchmarks.durable_failover --independent 8
```

The first command measures two **correlated** batches of 100 leases with
one interruption per batch. Each independent command runs **100 sequential
interruptions**, with one active task per interruption and a new workspace,
registration and submission each time. Each takes about 26 minutes.
The processes compete for the same task in each independent trial. The
driver checks the process count, requires exactly one winning dispatch
per task and verifies every stored result against the original task ID.

The owner first claims a task and renews its generation successfully.
Then the lab replaces only its socket with a non-listening Unix socket.
Starting at five seconds, renewal attempts must fail with
`DATABASE_UNAVAILABLE`. The other login continues polling a separate
socket on the same PostgreSQL server. A marker in the private directory
proves entry into a replacement handler before restoring the original path.
Each cut lasts over 15 seconds. After reconnection the replacement handler
probes the original generation using the original login and socket. Both
renewal and completion must return `STALE_LEASE` before that handler can
finish. A connection error at this stage fails the benchmark.

Recovery time uses the host monotonic clock from endpoint cut to handler
entry. A separate lower bound uses the request time of each successful
pre-cut renewal. Leases can already be partway through their 15 seconds
at the moment of the cut. In correlated batches an early handler can
therefore start less than 15 seconds after isolation. Each 100-sample set
must meet the original 30-second p99 budget. Each batch or independent
trial has a 60-second recovery deadline.

The first implementation reused a private directory between batches,
and the retained refusal socket caused `OSError: [Errno 48] Address already
in use`. The benchmark now separates the two process counts and names
each sequential trial's retained socket after that trial. The tests cover
routing, socket retention, missing takeover, false-positive stale probes,
the exact sample count and the p99 threshold.

```text
$ python -m pytest -o addopts= -q tests/durable/test_failover_drill.py --tb=short
13 passed in 0.05s
```

Black, isort, Flake8 (88 columns) and strict mypy passed. pytest-asyncio
warned about its unset default fixture loop scope. These checks exercise
connection refusal and fresh login attempts on one machine. They exclude
silent packet loss, physical host isolation and independent power failures.
The independent trials reuse a process pool and database within each cohort,
so they share resources and do not establish statistical independence.

## Independent cuts · 2026-12-23

Each command ran against its own private PostgreSQL 17.12 cluster. Both
cohorts ran concurrently from 10:09:55 to 10:35:14 CST on Darwin arm64
with Python 3.12.16 and pg8000 1.31.8. The benchmark and runtime were
copied into a private snapshot before execution. Its fingerprint from
`shasum benchmarks/durable_failover.py maple/durable/*.{py,sql} |shasum`
was `32d493df82f47bbcfb7640ab8244564013ae1ba6`. The integrated runtime
subsequently changed the submission schema check and replay barrier.
The benchmark, worker ownership transitions and fencing paths were the
same. The integrated controls appear below.

The two commands exited 0. Cross-checking the emitted JSONL and retained
lab directories found 200 distinct workspaces, each with its own fault,
start and restoration markers. All 200 isolated renewals failed with
`DATABASE_UNAVAILABLE`, followed by 200 stale renewal and 200 stale
completion refusals. Neither stopped cluster retained a postmaster PID.

| Contenders | Cuts | p50 ms | p95 ms | p99 ms | Max ms |
| --- | --- | --- | --- | --- | --- |
| 2 | 100 | 15041.146 | 15096.864 | 15104.346 | 15104.847 |
| 8 | 100 | 15020.343 | 15055.048 | 15070.301 | 15107.034 |

The table uses nearest ranks. Final process output follows.

```text
$ python -m benchmarks.durable_failover --independent 2
{"workers": 2, "independent_cuts": 100, "shortest_isolation_seconds": 15.100033, "p99_seconds": 15.104346}
$ python -m benchmarks.durable_failover --independent 8
{"workers": 8, "independent_cuts": 100, "shortest_isolation_seconds": 15.100035, "p99_seconds": 15.070301}
```

Recovery times in milliseconds, in trial order, extracted from recovery_ms.

### 2 contenders

```text
15071.772 15024.319 15014.500 15023.450 15024.447 15038.579 15009.068 15024.176 15088.100 15034.939
15052.020 15008.173 15067.308 15009.411 15084.751 15104.847 15074.837 15033.027 15004.818 15069.776
15057.817 15005.023 15040.858 15097.753 15064.056 15009.580 15020.786 15009.940 15074.104 15065.799
15051.531 15058.873 15078.877 15077.664 15024.755 15017.202 15037.316 15037.989 15025.556 15043.761
15059.855 15027.509 15088.734 15034.743 15042.599 15007.954 15055.391 15065.194 15039.712 15028.981
15057.543 15063.426 15027.328 15031.918 15066.022 15012.706 15098.752 15089.586 15042.799 15011.138
15035.900 15024.114 15040.586 15096.864 15041.647 15066.805 15041.763 15064.906 15064.562 15088.838
15028.090 15055.646 15093.242 15040.014 15037.087 15026.480 15013.035 15033.656 15076.647 15014.691
15049.438 15016.573 15064.080 15011.700 15078.946 15016.269 15082.752 15100.596 15041.146 15091.725
15029.718 15018.880 15023.779 15013.967 15049.990 15104.346 15036.549 15096.499 15055.529 15054.116
```

### 8 contenders

```text
15005.514 15011.000 15008.361 15017.511 15027.673 15036.300 15028.688 15018.918 15005.121 15036.470
15027.832 15023.488 15012.092 15020.339 15012.894 15013.120 15005.141 15005.921 15047.722 15060.240
15031.148 15023.342 15025.056 15025.962 15017.250 15021.862 15018.502 15027.902 15008.772 15019.760
15015.803 15016.324 15006.758 15026.304 15046.223 15026.326 15024.376 15005.170 15033.176 15006.713
15046.938 15050.296 15011.779 15017.671 15005.216 15020.343 15032.607 15022.892 15016.710 15023.206
15004.959 15041.762 15016.483 15043.354 15017.587 15005.036 15007.871 15031.118 15034.717 15033.943
15018.190 15020.831 15011.726 15070.301 15022.612 15052.443 15012.259 15029.569 15017.088 15037.632
15003.422 15027.138 15010.874 15055.048 15041.514 15049.095 15030.945 15021.726 15020.267 15017.494
15019.746 15027.201 15033.286 15040.024 15030.736 15008.850 15013.391 15010.067 15029.099 15068.270
15009.602 15010.732 15020.061 15040.523 15004.132 15015.987 15004.975 15107.034 15008.584 15061.144
```

## Integrated controls · 2026-12-23

The default and correlated modes ran concurrently on separate fresh
clusters against 3011e3d with the working benchmark. Both exited 0. Each
line with a workspace records 100 recovered tasks. In partition mode each
batch experienced a single shared outage. The default mode withheld
renewal. The retained lab lines identify the two private partition clusters.

```text
$ MAPLE_TEST_POSTGRES=1 python -m benchmarks.durable_failover
{"workspace": "failover_8714691086064fc1ae991d6ad6d1acea", "workers": 2, "stale_renewals_denied": 100, "stale_completions_denied": 100, "recovery_ms": [15083.576, 15087.367, 15092.138, 15096.337, 15097.888, 15101.938, 15108.011, 15111.729, 15117.068, 15119.99, 15124.627, 15128.516, 15133.102, 15136.975, 15141.998, 15146.438, 15152.447, 15155.301, 15161.652, 15164.326, 15172.588, 15175.022, 15180.797, 15184.119, 15188.233, 15190.564, 15197.106, 15200.436, 15208.261, 15211.449, 15215.112, 15219.322, 15222.464, 15226.881, 15232.464, 15235.596, 15241.904, 15244.765, 15249.812, 15252.534, 15258.685, 15261.03, 15270.131, 15273.315, 15299.653, 15300.93, 15314.202, 15318.135, 15321.441, 15326.156, 15327.874, 15331.079, 15339.092, 15341.819, 15348.303, 15351.337, 15356.663, 15359.338, 15364.33, 15367.621, 15374.114, 15377.588, 15382.444, 15385.177, 15390.725, 15394.081, 15400.769, 15404.308, 15411.583, 15413.478, 15418.559, 15421.266, 15426.647, 15430.144, 15439.637, 15442.831, 15449.73, 15452.021, 15461.899, 15465.369, 15472.265, 15475.116, 15483.98, 15487.458, 15496.77, 15499.649, 15508.913, 15511.437, 15516.853, 15520.375, 15527.971, 15530.771, 15541.375, 15543.797, 15548.669, 15552.453, 15559.802, 15562.857, 15573.592, 15576.819], "p99_seconds": 15.573592}
{"workspace": "failover_5b4d622674814df88b5209958acd160c", "workers": 8, "stale_renewals_denied": 100, "stale_completions_denied": 100, "recovery_ms": [15004.724, 15005.032, 15005.112, 15005.132, 15005.325, 15005.337, 15006.102, 15006.403, 15006.643, 15006.794, 15006.949, 15007.086, 15007.108, 15007.625, 15007.638, 15007.723, 15007.81, 15008.012, 15008.157, 15008.18, 15008.242, 15008.287, 15008.407, 15008.43, 15008.511, 15008.736, 15008.784, 15008.96, 15008.967, 15009.044, 15009.154, 15009.362, 15009.475, 15009.508, 15009.538, 15010.018, 15010.214, 15010.84, 15010.85, 15010.909, 15010.915, 15011.238, 15011.245, 15011.617, 15012.63, 15012.811, 15013.149, 15013.374, 15013.399, 15013.817, 15013.822, 15013.842, 15013.992, 15014.645, 15015.042, 15015.177, 15016.435, 15017.617, 15017.991, 15018.12, 15018.258, 15018.664, 15018.772, 15019.256, 15019.656, 15020.535, 15020.736, 15021.025, 15021.556, 15024.764, 15031.182, 15039.966, 15046.998, 15048.564, 15057.725, 15063.615, 15066.152, 15066.562, 15068.481, 15070.275, 15070.3, 15070.716, 15070.803, 15072.279, 15072.341, 15072.652, 15075.236, 15077.8, 15080.058, 15081.484, 15084.475, 15085.689, 15087.139, 15088.367, 15090.705, 15094.685, 15097.913, 15101.335, 15105.404, 15108.404], "p99_seconds": 15.105404}
$ python -m benchmarks.durable_failover --partition
{"retained_lab": "/tmp/maple-failover-0n3p57no"}
{"workspace": "failover_695b5799514e4564878f3f6c69c8fb5c", "workers": 2, "stale_renewals_denied": 100, "stale_completions_denied": 100, "recovery_ms": [14812.321, 14822.978, 15133.396, 15141.362, 15185.48, 15215.717, 15229.611, 15240.866, 15248.199, 15258.224, 15265.46, 15274.896, 15283.125, 15293.715, 15300.505, 15309.396, 15316.197, 15326.296, 15333.964, 15344.285, 15352.028, 15362.257, 15368.278, 15378.783, 15382.274, 15398.211, 15401.843, 15414.582, 15417.668, 15433.647, 15435.702, 15452.339, 15454.277, 15469.909, 15470.354, 15499.119, 15499.299, 15537.801, 15537.827, 15604.529, 15610.799, 15635.907, 15638.61, 15667.147, 15668.632, 15693.38, 15695.24, 15709.051, 15711.542, 15724.571, 15728.606, 15742.685, 15746.98, 15760.792, 15765.111, 15777.78, 15781.374, 15796.409, 15799.371, 15812.86, 15816.338, 15828.806, 15833.009, 15847.208, 15851.687, 15866.058, 15869.296, 15883.082, 15886.914, 15900.153, 15904.228, 15918.644, 15923.297, 15943.965, 15948.306, 15965.378, 15967.664, 15982.21, 15984.222, 15998.701, 16003.102, 16014.997, 16019.155, 16030.85, 16035.464, 16048.03, 16051.294, 16065.112, 16068.42, 16082.763, 16085.71, 16097.817, 16101.37, 16114.9, 16119.582, 16133.374, 16137.41, 16149.243, 16154.051, 16167.777], "isolated_renewals_denied": 100, "isolated_seconds": 15.10495, "p99_seconds": 16.154051}
{"retained_lab": "/tmp/maple-failover-6f0wd9j4"}
{"workspace": "failover_4491399faf3c42f386d7eb1cf6c85009", "workers": 8, "stale_renewals_denied": 100, "stale_completions_denied": 100, "recovery_ms": [14760.268, 14791.345, 14818.632, 14819.19, 14826.376, 14845.598, 14846.064, 14926.829, 15121.605, 15129.129, 15129.715, 15129.977, 15144.016, 15147.591, 15148.614, 15150.298, 15153.901, 15154.523, 15155.752, 15155.954, 15169.627, 15170.065, 15173.658, 15173.82, 15178.885, 15179.446, 15181.8, 15183.127, 15195.96, 15196.995, 15199.217, 15199.553, 15202.634, 15206.477, 15206.547, 15206.772, 15222.718, 15223.262, 15224.992, 15226.569, 15230.14, 15230.388, 15232.095, 15234.126, 15243.196, 15248.278, 15250.795, 15252.284, 15256.2, 15257.162, 15258.155, 15259.824, 15270.852, 15275.559, 15275.609, 15276.88, 15281.914, 15282.548, 15283.588, 15284.251, 15296.407, 15300.199, 15300.896, 15303.673, 15306.535, 15307.448, 15310.759, 15311.13, 15318.331, 15325.2, 15327.25, 15328.631, 15331.53, 15334.107, 15336.168, 15336.403, 15345.269, 15347.858, 15350.775, 15354.297, 15356.408, 15357.844, 15359.229, 15371.213, 15374.382, 15376.11, 15382.309, 15382.925, 15382.943, 15385.579, 15396.731, 15400.073, 15401.964, 15402.093, 15406.798, 15408.252, 15418.481, 15425.027, 15463.709, 15477.549], "isolated_renewals_denied": 100, "isolated_seconds": 15.104824, "p99_seconds": 15.463709}
```
